"""Effective-moment indexes with arrival-prefix knowledge and selective rebuilding."""
import bisect
import copy
from collections import defaultdict
from legacy_domain import Failure, deadline, require


class TemporalMixin:
    def init_temporal(self):
        self.sequence = 0
        self.accepted_days = []
        self.scan_floor = self.known_floor = 0
        self.scan_events = defaultdict(list)
        self.change_events = defaultdict(list)
        self.advisory_events = defaultdict(list)
        self.acceptances = defaultdict(list)
        self.temporal_intervals = defaultdict(dict)
        self.base_deployments = copy.deepcopy(self.deployments)
        self.base_openings = {}

    def route(self, method, path, caller):
        parts = path.split('/')
        if method == 'POST' and path == '/acceptances':
            if caller != 'role:ops' and not caller.startswith('team:'):
                raise Failure(403, 'forbidden')
            return 'acceptances', None
        if method == 'POST' and len(parts) == 4 and parts[1] == 'advisories' and parts[3] in ('amendments', 'withdrawal'):
            if caller != 'role:feed':
                raise Failure(403, 'forbidden')
            if parts[2] not in self.advisories:
                raise Failure(404, 'not_found')
            return parts[3], parts[2]
        return super().route(method, path, caller)

    def advisory_json(self, advisory):
        return {**super().advisory_json(advisory),
                'amended_day': advisory.get('amended_day'), 'withdrawn_day': advisory.get('withdrawn_day')}

    def accepted_until(self, did, aid, day, cutoff=None):
        values = [until for start, seq, until in self.acceptances.get((did, aid), ())
                  if start <= day <= until and (cutoff is None or seq <= cutoff)]
        return max(values) if values else None

    def current_exposure_json(self, did, aid):
        result = super().current_exposure_json(did, aid)
        result['accepted_until'] = self.accepted_until(did, aid, self.day, getattr(self, 'view_cutoff', None))
        result['overdue'] = result['overdue'] and result['accepted_until'] is None
        return result

    def weight(self, did, aid, day, fix_by=None):
        if self.accepted_until(did, aid, day, getattr(self, 'view_cutoff', None)) is not None:
            return 0
        return super().weight(did, aid, day, fix_by)

    def current_read(self, route, identifier, caller, query):
        if route != 'summary':
            return super().current_read(route, identifier, caller, query)
        if self.summary_cache is None:
            count = overdue = exploited = risk = 0
            cutoff = getattr(self, 'view_cutoff', None)
            for did, active in self.exposures.items():
                criticality = self.deployments[did]['criticality']
                count += len(active)
                for aid, (_, fix_by) in active.items():
                    advisory = self.advisories[aid]
                    flagged = advisory['exploited_day'] is not None
                    exploited += flagged
                    if self.accepted_until(did, aid, self.day, cutoff) is not None:
                        continue
                    late = self.day > fix_by
                    overdue += late
                    risk += criticality * advisory['severity'] * (10 if flagged else 1) * (5 if late else 1)
            self.summary_cache = dict(day=self.day, open_exposures=count, overdue=overdue,
                                      exploited_open=exploited, risk=risk)
        return dict(self.summary_cache)

    def eligible(self, day, excluded=()):
        for did, key, aids in super().eligible(day, excluded):
            aids = tuple(aid for aid in aids if self.accepted_until(did, aid, day) is None)
            if aids:
                yield did, key, aids

    def pair_intervals(self, did, aid, cutoff=None):
        from domain import contains, version
        advisory = self.advisories[aid]
        package = advisory['ecosystem'], advisory['package']
        events = [(day, seq, 'scan', packages.get(package))
                  for day, seq, packages in self.scan_events[did] if cutoff is None or seq <= cutoff]
        events += [(day, seq, 'advisory', value) for day, seq, value in self.advisory_events[aid]
                   if cutoff is None or seq <= cutoff]
        events.sort(key=lambda event: event[:2])
        text = None
        revision = None
        opened = None
        intervals = []
        for day, seq, kind, value in events:
            if kind == 'scan':
                text = value
            else:
                revision = value
            exposed = (text is not None and revision is not None and revision.get('withdrawn_day') is None
                       and contains(revision, version(package[0], text)))
            if exposed and opened is None:
                opened = self.base_openings.get((did, aid), day) if seq == 0 else day
            elif not exposed and opened is not None:
                intervals.append((opened, day))
                opened = None
        if opened is not None:
            intervals.append((opened, None))
        return intervals

    def rebuild(self, did, aids=None):
        if aids is None:
            aids = set(self.temporal_intervals[did])
            for _, _, packages in self.scan_events[did]:
                for package in packages:
                    aids.update(self.by_package.get(package, ()))
        for aid in aids:
            intervals = self.pair_intervals(did, aid)
            self.temporal_intervals[did][aid] = intervals
            if intervals and intervals[-1][1] is None:
                opened = intervals[-1][0]
                self.exposures[did][aid] = opened, opened + deadline(self.advisories[aid]['severity'])
            else:
                self.exposures[did].pop(aid, None)

    def apply(self, route, identifier, body, saved_plan=None, caller=None):
        from domain import package_key, version, validate_ranges
        day = body['day']
        seq = self.sequence + 1
        if route in ('amendments', 'withdrawal', 'exploited'):
            advisory = self.advisories[identifier]
            if advisory.get('withdrawn_day') is not None:
                raise Failure(409, 'withdrawn')
            if route == 'exploited':
                if advisory['exploited_day'] is not None:
                    raise Failure(409, 'already_exploited')
                if body.get('since', day) < advisory['published_day']:
                    raise Failure(409, 'before_publication')
                advisory['exploited_day'] = body.get('since', day)
            elif route == 'withdrawal':
                advisory['withdrawn_day'] = day
            else:
                if 'ranges' in body:
                    validate_ranges(advisory['ecosystem'], body['ranges'])
                    advisory['ranges'] = copy.deepcopy(body['ranges'])
                    advisory['bounds'] = [(version(advisory['ecosystem'], span['introduced']) if span['introduced'] is not None else None,
                                           version(advisory['ecosystem'], span['fixed']) if span['fixed'] is not None else None)
                                          for span in body['ranges']]
                if 'severity' in body:
                    advisory['severity'] = body['severity']
                advisory['amended_day'] = day
            result = 200, {'advisory': self.advisory_json(advisory)}
        elif route == 'acceptances':
            did, aid = body['deployment_id'], body['advisory_id']
            self.deployment(did, caller or 'role:ops')
            if aid not in self.exposures[did]:
                raise Failure(409, 'not_exposed')
            self.acceptances[did, aid].append((day, seq, body['until']))
            result = 201, {'acceptance': dict(deployment_id=did, advisory_id=aid, **{'from': day, 'until': body['until']})}
        elif route == 'scans':
            packages = {package_key(item): item['version'] for item in body['packages']}
            if any(version(key[0], text) not in self.releases.get(key, {}) for key, text in packages.items()):
                raise Failure(409, 'unknown_release')
            bisect.insort(self.scan_events[identifier], (day, seq, packages), key=lambda row: row[:2])
            latest = self.scan_events[identifier][-1]
            self.deployments[identifier]['packages'] = latest[2]
            self.deployments[identifier]['last_scan_day'] = latest[0]
            self.via_cache.pop(identifier, None)
            self.rebuild(identifier)
            result = 200, {'deployment': self.deployment_json(self.deployments[identifier])}
        else:
            result = super().apply(route, identifier, body, saved_plan, caller)
        self.sequence = seq
        self.accepted_days.append((max(self.day, day), seq))
        if route == 'changes':
            self.change_events[identifier].append((day, seq, {key: copy.deepcopy(body[key]) for key in ('criticality', 'windows') if key in body}))
        if route in ('advisories', 'amendments', 'withdrawal', 'exploited'):
            aid = body['advisory_id'] if route == 'advisories' else identifier
            advisory = self.advisories[aid]
            advisory.setdefault('amended_day', None)
            advisory.setdefault('withdrawn_day', None)
            self.advisory_events[aid].append((day, seq, copy.deepcopy(advisory)))
            self.release_intervals.pop((advisory['ecosystem'], advisory['package']), None)
            if route != 'exploited':
                for did in self.deployments:
                    self.rebuild(did, (aid,))
        self.summary_cache = None
        self.history_views.clear()
        return result

    def historical_view(self, day, cutoff=None):
        key = day, cutoff
        if key in self.history_views:
            return self.history_views[key]
        view = copy.copy(self)
        view.day, view.summary_cache, view.via_cache, view.view_cutoff = day, None, {}, cutoff
        visible = lambda row: row[0] <= day and (cutoff is None or row[1] <= cutoff)
        view.deployments = copy.deepcopy(self.base_deployments)
        view.advisories, view.exposures = {}, defaultdict(dict)
        for did, dep in view.deployments.items():
            for row in self.change_events[did]:
                if visible(row):
                    dep.update(row[2])
            scans = [row for row in self.scan_events[did] if visible(row)]
            if scans:
                dep['last_scan_day'], _, dep['packages'] = scans[-1]
        for aid, rows in self.advisory_events.items():
            revisions = [row for row in rows if visible(row)]
            if not revisions:
                continue
            advisory = copy.deepcopy(revisions[-1][2])
            # A late exploit is effective at since, but visible only after its arrival.
            flags = [row[2]['exploited_day'] for row in rows
                     if row[2]['exploited_day'] is not None and (cutoff is None or row[1] <= cutoff)]
            advisory['exploited_day'] = min(flags) if flags and min(flags) <= day else None
            view.advisories[aid] = advisory
        for did in view.deployments:
            # Later non-scan mutations cannot rewrite this earlier effective day.
            # Only a subsequently received scan effective by this day can make
            # today's interval index differ from the requested knowledge prefix.
            revised = cutoff is not None and any(row[0] <= day and row[1] > cutoff
                                                 for row in self.scan_events[did])
            for aid in view.advisories:
                intervals = (self.pair_intervals(did, aid, cutoff) if revised
                             else self.temporal_intervals[did].get(aid, ()))
                for opened, closed in reversed(intervals):
                    if opened <= day and (closed is None or day < closed):
                        view.exposures[did][aid] = opened, opened + deadline(view.advisories[aid]['severity'])
                        break
        if len(self.history_views) >= 2:
            self.history_views.pop(next(iter(self.history_views)))
        self.history_views[key] = view
        return view

    def read(self, route, identifier, caller, query):
        if route not in ('exposures', 'summary', 'deployment'):
            return self.current_read(route, identifier, caller, query)
        allowed = {'as_of'}
        if route != 'deployment':
            allowed.add('known')
        if route == 'exposures':
            allowed |= {'deployment_id', 'ecosystem', 'limit', 'after'}
        require(set(query) <= allowed and all(len(values) == 1 for values in query.values()))
        rest = {name: values for name, values in query.items() if name not in ('as_of', 'known')}
        current = self.current_read(route, identifier, caller, rest)
        if 'as_of' not in query:
            require('known' not in query)
            return current
        text = query['as_of'][0]
        require(text.isascii() and text.isdigit())
        day = int(text)
        require(self.history_floor <= day <= self.day)
        cutoff = None
        if 'known' in query:
            text = query['known'][0]
            require(text.isascii() and text.isdigit())
            known = int(text)
            require(max(day, self.known_floor) <= known <= self.day)
            index = bisect.bisect_right(self.accepted_days, known, key=lambda row: row[0])
            cutoff = self.accepted_days[index - 1][1] if index else 0
        return self.historical_view(day, cutoff).current_read(route, identifier, caller, rest)
