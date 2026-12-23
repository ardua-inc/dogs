/**
 * Weight history line chart, drawn as SVG to fit its container.
 * points: [{date: 'YYYY-MM-DD', value: number}], oldest first, at least two.
 */
function drawWeightChart(container, points, unit) {
    const HEIGHT = 220;
    const MARGIN = {top: 16, right: 16, bottom: 28, left: 44};
    const COLOR = '#257de0';
    const DAY_MS = 86400000;

    const times = points.map(point => Date.parse(point.date));
    let selected = null;

    const tooltip = document.createElement('div');
    tooltip.className = 'weight-tooltip';
    tooltip.hidden = true;

    function element(name, attributes, parent) {
        const node = document.createElementNS('http://www.w3.org/2000/svg', name);
        Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
        if (parent) parent.appendChild(node);
        return node;
    }

    // Round tick values covering the data, about four steps apart
    function valueTicks() {
        const values = points.map(point => point.value);
        const low = Math.min(...values);
        const high = Math.max(...values);
        const rough = Math.max(high - low, 1) / 4;
        const magnitude = 10 ** Math.floor(Math.log10(rough));
        const step = [1, 2, 5, 10].map(n => n * magnitude).find(n => n >= rough);
        const first = Math.floor(low / step);
        const last = Math.max(Math.ceil(high / step), first + 1);
        const decimals = step < 1 ? 1 : 0;
        return Array.from({length: last - first + 1}, (_, i) => {
            const value = (first + i) * step;
            return {value: value, label: value.toFixed(decimals)};
        });
    }

    function draw() {
        const width = container.clientWidth;
        if (!width) return;

        const ticks = valueTicks();
        const minValue = ticks[0].value;
        const maxValue = ticks[ticks.length - 1].value;
        const firstTime = times[0];
        const span = times[times.length - 1] - firstTime;
        const plotWidth = width - MARGIN.left - MARGIN.right;
        const bottom = HEIGHT - MARGIN.bottom;
        // Entries all on one day sit in the middle rather than dividing by zero
        const x = time => MARGIN.left + (span ? (time - firstTime) / span : 0.5) * plotWidth;
        const y = value => bottom - (value - minValue) / (maxValue - minValue) * (bottom - MARGIN.top);

        const svg = element('svg', {
            width: width, height: HEIGHT, tabindex: 0, role: 'img',
            'aria-label': `Weight in ${unit} from ${points[0].date} to ${points[points.length - 1].date}. `
                + 'Use the arrow keys to read each entry; the table below lists them all.'
        });

        ticks.forEach((tick, i) => {
            element('line', {
                x1: MARGIN.left, x2: width - MARGIN.right, y1: y(tick.value), y2: y(tick.value),
                stroke: i === 0 ? '#c2c2c2' : '#e7e7e7'
            }, svg);
            element('text', {
                x: MARGIN.left - 8, y: y(tick.value) + 4, 'text-anchor': 'end'
            }, svg).textContent = tick.label;
        });

        const dateTicks = span ? Math.min(Math.floor(plotWidth / 110), 5, Math.round(span / DAY_MS)) : 0;
        for (let i = 0; i <= dateTicks; i++) {
            const time = firstTime + Math.round(span * (dateTicks ? i / dateTicks : 0) / DAY_MS) * DAY_MS;
            const anchor = !dateTicks ? 'middle' : i === 0 ? 'start' : i === dateTicks ? 'end' : 'middle';
            element('text', {
                x: x(time), y: HEIGHT - 8, 'text-anchor': anchor
            }, svg).textContent = new Date(time).toISOString().slice(0, 10);
        }

        const path = points.map((point, i) => `${x(times[i])},${y(point.value)}`).join(' L');
        element('path', {
            d: `M${path} L${x(times[times.length - 1])},${bottom} L${x(firstTime)},${bottom} Z`,
            fill: COLOR, 'fill-opacity': 0.1
        }, svg);
        element('path', {
            d: `M${path}`, fill: 'none', stroke: COLOR,
            'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round'
        }, svg);
        const crosshair = element('line', {
            y1: MARGIN.top, y2: bottom, stroke: '#c2c2c2', visibility: 'hidden'
        }, svg);
        const dots = points.map((point, i) => element('circle', {
            cx: x(times[i]), cy: y(point.value), r: 4, fill: COLOR, stroke: 'white', 'stroke-width': 2
        }, svg));

        function select(index) {
            selected = index;
            const active = index !== null;
            tooltip.hidden = !active;
            crosshair.setAttribute('visibility', active ? 'visible' : 'hidden');
            dots.forEach((dot, i) => dot.setAttribute('r', i === index ? 6 : 4));
            if (!active) return;

            const position = x(times[index]);
            crosshair.setAttribute('x1', position);
            crosshair.setAttribute('x2', position);
            const value = document.createElement('strong');
            value.textContent = `${points[index].value.toFixed(1)} ${unit}`;
            tooltip.replaceChildren(value, points[index].date);
            // Sit beside the crosshair, on whichever side has room
            const left = position + 10 + tooltip.offsetWidth > width
                ? position - 10 - tooltip.offsetWidth : position + 10;
            tooltip.style.left = `${Math.max(left, 0)}px`;
        }

        function selectNearest(event) {
            const pointerX = event.clientX - svg.getBoundingClientRect().left;
            const pointerY = event.clientY - svg.getBoundingClientRect().top;
            const distance = i => Math.abs(x(times[i]) - pointerX) * 1000
                + Math.abs(y(points[i].value) - pointerY);  // Same-day entries: nearest height
            select(points.reduce((best, _, i) => distance(i) < distance(best) ? i : best, 0));
        }

        svg.addEventListener('pointermove', selectNearest);
        svg.addEventListener('pointerdown', selectNearest);
        svg.addEventListener('pointerleave', () => select(null));
        svg.addEventListener('blur', () => select(null));
        svg.addEventListener('keydown', event => {
            const step = {ArrowLeft: -1, ArrowRight: 1}[event.key];
            if (!step) return;
            event.preventDefault();
            const start = selected === null ? (step > 0 ? -1 : points.length) : selected;
            select(Math.min(Math.max(start + step, 0), points.length - 1));
        });

        container.replaceChildren(svg, tooltip);
        select(null);
    }

    draw();
    let drawnWidth = container.clientWidth;
    window.addEventListener('resize', () => {
        if (container.clientWidth !== drawnWidth) {
            drawnWidth = container.clientWidth;
            draw();
        }
    });
}
