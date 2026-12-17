"use strict";
const tokenInput = document.querySelector('[data-testid="dashboard-token"]');
const fleet = document.getElementById("fleet");
const error = document.getElementById("error");
const status = document.getElementById("status");
const filter = document.getElementById("ecosystem");
const rows = document.getElementById("exposures");
const buttons = [document.getElementById("open"), document.getElementById("refresh")];
let generation = 0;

// JSON integer tokens become decimal strings before JSON.parse, so large days
// and deadlines never pass through JavaScript's floating-point number type.
function exactJSON(text) {
  return JSON.parse(text.replace(/"(?:\\.|[^"\\])*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
    value => value[0] === '"' ? value : JSON.stringify(value)));
}
async function request(path, token) {
  const response = await fetch(path, {headers: {Authorization: "Bearer " + token}, cache: "no-store"});
  if (!response.ok) {
    const failure = new Error(response.status === 401 || response.status === 403
      ? "This workspace needs an operations token. Check your token and try again."
      : "The fleet could not be read. Please try refreshing the workspace.");
    throw failure;
  }
  return exactJSON(await response.text());
}
function element(tag, className, text, testId) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  if (testId) node.dataset.testid = testId;
  return node;
}
function clearFleet() {
  fleet.hidden = true;
  rows.replaceChildren();
  document.querySelectorAll('[data-testid^="summary-"]').forEach(node => { node.textContent = ""; });
}
function render(summary, exposures) {
  const fields = {day: "day", "open-exposures": "open_exposures", overdue: "overdue",
    "exploited-open": "exploited_open", risk: "risk"};
  for (const [id, key] of Object.entries(fields)) {
    document.querySelector(`[data-testid="summary-${id}"]`).textContent = summary[key];
  }
  const fragment = document.createDocumentFragment();
  for (const exposure of exposures) {
    const id = `exposure-${exposure.deployment_id}/${exposure.advisory_id}`;
    const row = element("article", "exposure-row", undefined, id);
    row.setAttribute("role", "row");
    const deployment = element("div", "deployment-cell");
    deployment.setAttribute("role", "cell");
    deployment.append(element("span", "deployment-name", exposure.deployment_id),
      element("span", "advisory-name", exposure.advisory_id));
    const packageCell = element("div", "package-cell");
    packageCell.setAttribute("role", "cell");
    packageCell.append(element("span", "package-name", `${exposure.ecosystem} ${exposure.package}`, id + "-package"),
      element("span", "version", exposure.version, id + "-version"));
    const due = element("div", "due-cell");
    due.setAttribute("role", "cell");
    due.append(element("span", "due", exposure.fix_by, id + "-due"));
    const state = exposure.exploited ? "exploited" : exposure.overdue ? "overdue" : "open";
    const badge = element("span", "badge " + state, state, id + "-state");
    badge.setAttribute("role", "cell");
    row.append(deployment, packageCell, due, badge);
    fragment.append(row);
  }
  rows.replaceChildren(fragment);
  document.getElementById("empty").hidden = exposures.length !== 0;
  document.getElementById("row-count").textContent = exposures.length + (exposures.length === 1 ? " exposure in view" : " exposures in view");
  fleet.hidden = false;
}
async function loadFleet() {
  const current = ++generation;
  const token = tokenInput.value;
  const chosen = filter.value;
  clearFleet();
  error.hidden = true;
  status.textContent = "Reading the latest fleet activity…";
  buttons.forEach(button => { button.disabled = true; });
  try {
    const query = chosen ? "&ecosystem=" + encodeURIComponent(chosen) : "";
    const [summary, data] = await Promise.all([request("/summary", token), request("/exposures?limit=50" + query, token)]);
    if (current !== generation) return;
    render(summary, data.exposures);
    status.textContent = "Workspace updated. All values reflect the latest accepted activity.";
  } catch (failure) {
    if (current !== generation) return;
    clearFleet();
    error.textContent = failure.message;
    error.hidden = false;
    status.textContent = "Fleet data is hidden until the workspace can be read.";
  } finally {
    if (current === generation) buttons.forEach(button => { button.disabled = false; });
  }
}
document.getElementById("access-form").addEventListener("submit", event => { event.preventDefault(); loadFleet(); });
document.getElementById("refresh").addEventListener("click", loadFleet);
filter.addEventListener("change", loadFleet);
