import {setupWarnings, updateWarnings} from './posture-warnings.js';
import {assess, setup} from './ergonomics.js';
import {draw} from './plot.js';

const el = id => document.getElementById(id);
const trail = [];
let points = [], parents = [], names = [], lastFrame = -1;
let paused = false, rotating = false, angle = -Math.PI / 2;

function render() {
    draw(el('volume'), points, parents, names, trail, angle);
    draw(el('floor'), points, parents, names, trail);
}

el('pause').onclick = () => {
    paused = !paused;
    el('pause').setAttribute('aria-pressed', paused);
    el('pause').textContent = paused ? 'Resume view' : 'Pause view';
};
el('rotate').onclick = () => {
    rotating = !rotating;
    el('rotate').setAttribute('aria-pressed', rotating);
    el('rotate').textContent = rotating ? 'Stop rotation' : 'Rotate view';
};

async function update() {
    try {
        const state = await (await fetch('/pose', {cache: 'no-store'})).json();
        document.querySelector('.tag').textContent = state.source;
        el('status').textContent = {waiting:'Waiting for server', streaming:'Streaming', complete:'Complete'}[state.status] || state.status;
        updateWarnings(state);
        if (state.pose) {
            const {frame, timestamp, transforms} = state.pose;
            el('frames').firstChild.textContent = (frame + 1).toLocaleString() + ' ';
            el('joints').textContent = transforms.length;
            assess(state);
            if (frame < lastFrame) trail.length = 0;
            if (!paused && frame !== lastFrame) {
                points = transforms.map(joint => joint.translation.map(mm => mm / 1000));
                parents = state.parents || [];
                names = state.names || [];
                trail.push(points[0]);
                if (trail.length > 90) trail.shift();
                lastFrame = frame;
                render();
            }
        }
        if (!paused && rotating) {
            angle += .035;
            render();
        }
    } catch {
        updateWarnings({});
        el('status').textContent = 'Bridge offline';
    } finally {
        setTimeout(update, 40);
    }
}
window.addEventListener('resize', render);
render();
Promise.all([setup(), setupWarnings()]).then(update).catch(error => el("feedback").textContent = error.message);
