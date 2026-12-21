import {TRUNK, WHOLE_ARM, angleBetween, resetSmoothing, segment, smooth} from './posture-geometry.js';

// Back tilt: line fitted through the spine (pelvis to neck) against vertical.
// Arm: line fitted through the whole arm (shoulder to wrist) against the torso's downward
// direction. Inner arm joints only help the fit; the angle is taken at the shoulder.
const rules = [
    {key: 'trunk', label: 'Back tilt', action: 'Straighten your back.'},
    {key: 'left', label: 'Left arm', action: 'Lower your left arm.'},
    {key: 'right', label: 'Right arm', action: 'Lower your right arm.'},
];
const since = new Map();   // rule -> time the smoothed angle went over the threshold
const below = new Map();   // rule -> time it dropped back under (cleared if it rises again)
let previousTime;
let settings;

export async function setupWarnings() {
    const response = await fetch('posture-settings.json', {cache: 'no-store'});
    if (!response.ok) throw Error('Cannot load posture warning settings');
    settings = await response.json();
    settings.smoothingSeconds ??= 0.3;
    settings.graceSeconds ??= 0.5;
}

function clear() {
    since.clear();
    below.clear();
    resetSmoothing();
}

export function updateWarnings(state) {
    const output = document.getElementById('posture-warning');
    const measurements = document.getElementById('posture-measurements');
    const time = state.pose?.timestamp / 1e6;
    if (state.status !== 'streaming' || !Number.isFinite(time)) {
        clear();
        previousTime = undefined;
        output.textContent = 'Waiting for live pose data';
        output.classList.remove('critical');
        measurements.textContent = '';
        return;
    }
    if (time === previousTime) return;   // same frame polled twice
    if (time < previousTime || time - previousTime > settings.maxSampleGapSeconds) clear();
    previousTime = time;

    const trunk = segment(state, TRUNK);
    const down = trunk?.map(coordinate => -coordinate);
    const warnings = [], readings = [];
    for (const {key, label, action} of rules) {
        const isTrunk = key === 'trunk';
        const {angleDegrees, holdSeconds} = settings[isTrunk ? 'trunk' : 'arm'];
        const raw = isTrunk ? angleBetween(trunk, [0, 0, 1])
            : angleBetween(segment(state, WHOLE_ARM(key)), down);
        const angle = smooth('warning-' + key, time, raw, settings.smoothingSeconds);

        if (angle === null) {
            since.delete(key);
            below.delete(key);
        } else if (angle > angleDegrees) {
            below.delete(key);
            if (!since.has(key)) since.set(key, time);
        } else if (since.has(key)) {
            // Under the threshold only briefly: treat as noise and keep the hold timer running.
            if (!below.has(key)) below.set(key, time);
            else if (time - below.get(key) >= settings.graceSeconds) {
                since.delete(key);
                below.delete(key);
            }
        }

        const held = since.has(key) ? time - since.get(key) : 0;
        if (since.has(key) && held >= holdSeconds) warnings.push(action);
        readings.push(angle === null ? label + ' unavailable'
            : label + ' ' + angle.toFixed(1) + '° / ' + angleDegrees + '°'
            + (since.has(key) ? ' (' + held.toFixed(1) + ' / ' + holdSeconds + ' s)' : ''));
    }
    const message = warnings.length ? 'Critical position. ' + warnings.join(' ') : 'No sustained posture warning';
    if (output.textContent !== message) output.textContent = message;
    output.classList.toggle('critical', warnings.length > 0);
    measurements.textContent = readings.join(' · ');
}
