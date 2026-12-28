"""Turn a public GitHub contribution calendar into a looping, standalone SVG."""
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import re
import sys


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.total = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-date" in attrs and "data-level" in attrs:
            self.days[date.fromisoformat(attrs["data-date"])] = int(attrs["data-level"])

    def handle_data(self, text):
        match = re.search(r"([\d,]+)\s+contributions?\s+in the last year", text)
        if match:
            self.total = int(match[1].replace(",", ""))


def read_calendar(source):
    calendar = Calendar()
    calendar.feed(source)
    days = calendar.days
    if not 365 <= len(days) <= 371 or not set(days.values()) <= set(range(5)):
        raise ValueError("Unexpected calendar. Keeping the last good animation.")
    start = min(days)
    start -= timedelta(days=(start.weekday() + 1) % 7)
    cells = {divmod((d - start).days, 7): level for d, level in days.items()}
    return cells, calendar.total


def path_for(cells, width):
    """Sweep toward older weeks. Each column has one direction, so the tail never crosses."""
    points = []
    row = 0
    for col in reversed(range(width)):
        points.append((col, row))
        # Alternate top-to-bottom and bottom-to-top passes. Cross empty weeks
        # horizontally, turning occasionally during a long gap in activity.
        if any(cells.get((col, r)) for r in range(7)) or col % 7 == 2:
            end = 6 - row
            direction = 1 if end > row else -1
            for row in range(row + direction, end + direction, direction):
                points.append((col, row))
    # End the round as soon as the last green square is gone.
    last = max((i for i, pos in enumerate(points) if cells.get(pos)), default=len(points)-1)
    return points[:last+1]


def render(cells, total):
    width = max(x for x, _ in cells) + 1
    route = path_for(cells, width)
    eaten = {pos: i for i, pos in enumerate(route) if cells.get(pos, 0)}
    assert len(eaten) == sum(v > 0 for v in cells.values())
    assert len(route) == len(set(route))
    assert all(abs(a-c)+abs(b-d)==1 for (a,b),(c,d) in zip(route,route[1:]))
    # A full board pauses briefly between rounds. Frame numbers are shared by
    # the moving body, the bite particles and the disappearing green cells.
    lead, tail = 3, 9
    frames = lead + len(route) + tail + 8
    duration = frames * 0.115
    colors = ['#203248','#146344','#1e9454','#38c96c','#8af699']
    w = 16 * width + 40
    def translate(x, y):
        return (22 + x*16, 50 + y*16)
    def pct(t):
        return f'{100*t/frames:.4f}%'
    style = []
    pellets = []
    for (x,y),level in sorted(cells.items()):
        a,b = translate(x,y)
        if not level:
            continue
        step = eaten[x,y] + lead
        name = f'b{step}'
        style.append(f'@keyframes {name}{{0%{{opacity:1}}{pct(step)},100%{{opacity:0}}}}')
        pellets.append(f'<rect x="{a}" y="{b}" width="12" height="12" rx="2" fill="{colors[level]}" style="animation-name:{name}"/>')
        style.append(f'@keyframes p{step}{{0%{{opacity:0}}{pct(step)}{{opacity:1}}{pct(step+3)},100%{{opacity:0}}}}')
        pellets.append(f'<path d="M{a-3} {b-3}h3v3h-3zM{a+12} {b-3}h3v3h-3zM{a-3} {b+12}h3v3h-3zM{a+12} {b+12}h3v3h-3z" fill="#fff197" opacity="0" style="animation-name:p{step}"/>')
    style.append('@keyframes crawl{0%,100%{transform:translate(-70px,0)}')
    for i,(x,y) in enumerate(route):
        a,b=translate(x,y)
        style.append(f'{pct(i+lead)}{{transform:translate({a+6}px,{b+6}px)}}')
    style.append(f'{pct(lead+len(route))}{{transform:translate(-70px,0)}}}}')
    rotation=[]
    for i,((x,y),(u,v)) in enumerate(zip(route,route[1:])):
        angle=90 if v<y else -90 if v>y else 0
        if not rotation or rotation[-1][1]!=angle:
            rotation.append((i,angle))
    style.append('@keyframes turn{'+''.join(f'{pct(t+lead)}{{transform:rotate({angle}deg)}}' for t,angle in rotation)+'}')
    body=[]
    for i,color in enumerate(['#ed8934','#f19737','#f8a239','#ffb63d','#ffc24b','#ffce57','#ffdb6b','#ffeb92','#fff4ac']):
        size=4 if i<2 else 5 if i<5 else 6
        body.append(f'<rect class="snake" x="{-size}" y="{-size}" width="{2*size}" height="{2*size}" rx="3" fill="{color}" style="animation-delay:{(tail-i)*.115:.3f}s"/>')
    title = f'{total:,} contributions' if total is not None else 'Contribution graph'
    sq=''.join(f'M{22+x*16} {50+y*16}h12v12h-12z' for x,y in cells)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 182" width="{w}" height="182" role="img">
<title>{title} · A gold snake eats the green squares on angorot89’s GitHub calendar.</title>
<style>
.food>* , .snake, .head {{animation-timing-function:steps(1,end);animation-duration:{duration:.3f}s;animation-iteration-count:infinite}}
.snake{{animation-name:crawl;transform:translate(-70px,0)}}.head{{animation-name:turn}}
{''.join(style)}
@media(prefers-reduced-motion:reduce){{.food>*,.snake,.head{{animation:none!important}}}}
</style>
<rect width="100%" height="100%" fill="#101c2b" rx="9"/>
<path d="M22 22h3v-3h6v3h3v-3h6v3h3v6h-3v3h-3v3h-3v3h-3v-3h-3v-3h-3v-3h-3z" fill="#ff7462"/>
<path d="M25 22h4v3h-4z" fill="#ffcf9c"/>
<g font-family="ui-monospace,monospace" font-weight="bold" font-size="16" fill="#ffdfa0">
<text x="55" y="34" letter-spacing="1">CONTRIBUTION SNAKE</text>
<text x="{w-22}" y="34" text-anchor="end" fill="#a1e6be">{title}</text></g>
<path d="{sq}" fill="{colors[0]}"/>
<g class="food">{''.join(pellets)}</g>
{''.join(body)}
<g class="snake"><g class="head">
<path fill="#ff776a" d="M-7-1h-4v-2h-2v2h2v2h-2v2h2v-2h4z"/>
<rect x="-8" y="-8" width="16" height="16" rx="4" fill="#ffe479"/>
<path d="M-4-5h3v3h-3zM-4 2h3v3h-3z" fill="#181d2a"/>
</g></g></svg>'''


if __name__ == '__main__':
    source = Path(sys.argv[1]).read_text()
    print(render(*read_calendar(source)))
