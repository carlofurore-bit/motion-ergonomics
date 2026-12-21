// Plotting: project joints, bones and trails onto the two canvases.
const palette = getComputedStyle(document.documentElement);
const color = name => palette.getPropertyValue('--' + name).trim();

export function draw(canvas, points, parents, names, trail, angle = null) {
    const {width, height} = canvas.getBoundingClientRect();
    if (!width || !height) return;
    const dpi = window.devicePixelRatio || 1;
    const w = Math.round(width * dpi), h = Math.round(height * dpi);
    if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
    }
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpi, 0, 0, dpi, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const scale = Math.min(width, height) / 3.15;

    function project([x, y, z]) {
        if (angle === null) return [width / 2 - y * scale, height / 2 - x * scale];
        const horizontal = x * Math.cos(angle) - y * Math.sin(angle);
        const depth = x * Math.sin(angle) + y * Math.cos(angle);
        return [width / 2 - horizontal * scale, height * .80 + (.38 * depth - z) * scale];
    }

    function line(coords, stroke, weight) {
        if (!coords.length) return;
        ctx.beginPath();
        coords.forEach((point, index) => {
            const [x, y] = project(point);
            if (index === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = stroke;
        ctx.lineWidth = weight;
        ctx.stroke();
    }

    for (let index = -3; index <= 3; index++) {
        const offset = index / 2;
        line([[offset,-1.5,0],[offset,1.5,0]], color('grid'), 1);
        line([[-1.5,offset,0],[1.5,offset,0]], color('grid'), 1);
    }
    line(trail, color('trail'), 1.5);
    parents.forEach((parent, joint) => {
        if (parent >= 0 && points[parent] && points[joint]) {
            line([points[parent], points[joint]], color('bone'), joint < 25 ? 2 : 1);
        }
    });
    points.forEach((point, index) => {
        ctx.beginPath();
        ctx.arc(...project(point), index === 0 ? 5 : index < 25 ? 3 : 1.5, 0, Math.PI * 2);
        ctx.fillStyle = color(index === 0 ? 'trail' : 'joint');
        ctx.fill();
    });
    ctx.font = 'bold 13px system-ui';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = color('joint');
    ctx.strokeStyle = color('panel');
    ctx.lineWidth = 3;
    for (const [name, label] of [['left_elbow', 'L'], ['right_elbow', 'R']]) {
        const point = points[names.indexOf(name)];
        if (!point) continue;
        const [x, y] = project(point);
        ctx.strokeText(label, x + 7, y - 7);
        ctx.fillText(label, x + 7, y - 7);
    }
}
