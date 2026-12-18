"""Independent comparators derived solely from the Exposure Stage2 specification."""
import re

NUMBER=r"(?:0|[1-9][0-9]{0,8})"
def require(value):
    if not value:raise ValueError("invalid version")

def parse(ecosystem,text):
    require(isinstance(text,str) and 0<len(text)<=64 and text.isascii())
    if ecosystem=="plain":
        require(re.fullmatch(rf"{NUMBER}\.{NUMBER}\.{NUMBER}",text))
        return tuple(map(int,text.split(".")))
    if ecosystem=="wren":
        m=re.fullmatch(rf"({NUMBER})\.({NUMBER})\.({NUMBER})(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?",text)
        require(m)
        prefix=tuple(map(int,m.group(1,2,3)))
        if m[4] is None:return prefix+(1,())
        ids=[]
        for part in m[4].split("."):
            if part.isdecimal():
                require(re.fullmatch(NUMBER,part));ids.append((1,int(part)))
            else:ids.append((0,part))
        return prefix+(0,tuple(ids))
    if ecosystem=="heron":
        m=re.fullmatch(rf"(?:({NUMBER})!)?({NUMBER}(?:\.{NUMBER}){{0,4}})(?:(a|b|rc|\.post|\.dev)({NUMBER}))?",text)
        require(m)
        release=tuple(map(int,m[2].split(".")))
        rank={".dev":0,"a":1,"b":2,"rc":3,None:4,".post":5}[m[3]]
        return (int(m[1] or 0),release+(0,)*(5-len(release)),rank,int(m[4] or 0))
    if ecosystem=="crane":
        parts=text.split(":");require(len(parts)<=2)
        if len(parts)==2:
            require(re.fullmatch(NUMBER,parts[0]));epoch=int(parts[0]);body=parts[1]
        else:epoch=0;body=parts[0]
        bits=body.split("-");require(len(bits)<=2)
        upstream=bits[0];revision=bits[1] if len(bits)==2 else "0"
        require(re.fullmatch(r"[0-9][A-Za-z0-9.+~]*",upstream))
        require(re.fullmatch(r"[A-Za-z0-9.+~]+",revision))
        require(all(len(run)<=9 for part in (upstream,revision) for run in re.findall(r"[0-9]+",part)))
        return epoch,upstream,revision
    raise ValueError("invalid ecosystem")

def nondigit_compare(left,right):
    def order(c):
        if c=="~":return (-1,0)
        if c=="":return (0,0)
        if c.isalpha():return (1,ord(c))
        return (2 if c=="." else 3,0)
    for index in range(max(len(left),len(right))):
        a=order(left[index:index+1]);b=order(right[index:index+1])
        if a!=b:return (a>b)-(a<b)
    return 0

def part_compare(left,right):
    li=ri=0
    while li<len(left) or ri<len(right):
        le=li;re_=ri
        while le<len(left) and not left[le].isdigit():le+=1
        while re_<len(right) and not right[re_].isdigit():re_+=1
        result=nondigit_compare(left[li:le],right[ri:re_])
        if result:return result
        li,ri=le,re_;le=li;re_=ri
        while le<len(left) and left[le].isdigit():le+=1
        while re_<len(right) and right[re_].isdigit():re_+=1
        a=int(left[li:le] or "0");b=int(right[ri:re_] or "0")
        if a!=b:return (a>b)-(a<b)
        li,ri=le,re_
    return 0

def compare(ecosystem,left,right):
    a,b=parse(ecosystem,left),parse(ecosystem,right)
    if ecosystem!="crane":return (a>b)-(a<b)
    if a[0]!=b[0]:return (a[0]>b[0])-(a[0]<b[0])
    return part_compare(a[1],b[1]) or part_compare(a[2],b[2])

def contains(ecosystem,text,ranges):
    return any((r["introduced"] is None or compare(ecosystem,text,r["introduced"])>=0) and
               (r["fixed"] is None or compare(ecosystem,text,r["fixed"])<0) for r in ranges)

ORDERED={
    "plain":["0.0.0","1.0.0","1.9.0","1.10.0","999999999.999999999.999999999"],
    "wren":["1.0.0-A","1.0.0-Z","1.0.0-a","1.0.0-a.0","1.0.0-z","1.0.0-0","1.0.0-0.a","1.0.0-1","1.0.0-9","1.0.0-10","1.0.0","1.1.0"],
    "heron":["2.0.dev0","2.0.dev1","2a0","2b0","2rc0","2rc1","2","2.post0","2.post1","2.0.0.0.1","1!0"],
    "crane":["1~~","1~","1","1A","1Z","1a","1z","1.","1+","2","2-1","2-A","2-.","2-+","1:0"]}
EQUAL={"plain":[("0.0.0","0.0.0")],"wren":[("1.0.0+a","1.0.0+0000000000000"),("1.0.0-rc.2+one","1.0.0-rc.2+two")],
       "heron":[("2","0!2.0.0.0.0"),("1.0rc1","1rc1")],"crane":[("1.02","0:1.2-00"),("1a","1a0-000")]}
INVALID={"plain":["1","1.0","01.0.0","1.0.0+x","1000000000.0.0"],
         "wren":["1.0.0-01","1.0.0-1000000000","1.0.0-","1.0.0+","1.0.0-a..b","1.0.0-ä","1.0.0+a_"],
         "heron":["01!2","2.00","1.2.3.4.5.6","2rc01","2.post1.dev0","2RC1","2.0+meta"],
         "crane":["01:1","a1","1-","1-a-b","1:1:1","1000000000","1-0000000000","1_0"]}

def self_check():
    checks=0
    for eco,versions in ORDERED.items():
        for index,left in enumerate(versions):
            for j,right in enumerate(versions):
                assert compare(eco,left,right)==(index>j)-(index<j),(eco,left,right)
                checks+=1
    for eco,pairs in EQUAL.items():
        for a,b in pairs:assert compare(eco,a,b)==0;(parse(eco,a),parse(eco,b));checks+=1
    for eco,versions in INVALID.items():
        for text in versions:
            try:parse(eco,text)
            except ValueError:pass
            else:raise AssertionError((eco,text))
            checks+=1
    return checks

if __name__=="__main__":print("oracle self-check cases",self_check())
