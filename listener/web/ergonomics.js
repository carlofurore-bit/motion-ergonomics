import {FOREARM, TRUNK, UPPER_ARM, angleBetween, cross, dot, joints, segment, smooth, subtract, unit}
    from './posture-geometry.js';

let settings, tables, lastTime, smoothed = {};
const SMOOTHING_SECONDS = 0.3;
const field = id => document.getElementById(id);
const limits = {armAdjustment:[-1,2], forearmAdjustment:[0,1], wrist:[1,4], twist:[1,2],
    neck:[1,6], trunk:[1,6], legs:[1,2], armMuscle:[0,1], armLoad:[0,3],
    bodyMuscle:[0,1], bodyLoad:[0,3]};

// Match worksheet scores by their named columns, independent of row order.
function lookup(table, scores) {
    const row = table.rows.find(row => table.inputs.every((label, index) => row[label] === scores[index]));
    if (!row) throw Error('Missing worksheet entry in ' + table.title);
    return row[table.result];
}

export async function setup() {
    [settings,tables] = await Promise.all(['settings.json','tables.json'].map(async path => {
        const response = await fetch(path);
        if (!response.ok) throw Error('Cannot load '+path);
        return response.json();
    }));
    const form = field('settings');
    for (const key of ['side', ...Object.keys(limits)]) {
        const label = document.createElement('label');
        label.textContent = key.replace(/([A-Z])/g,' $1');
        const input = document.createElement(key === 'side' ? 'select' : 'input');
        if (key === 'side') {
            for (const side of ['left','right']) input.add(new Option(side,side));
        } else {
            input.type = 'number';
            input.min = limits[key][0];
            if (Number.isFinite(limits[key][1])) input.max = limits[key][1];
            input.step = '1';
        }
        input.value = settings[key] ?? '';
        input.oninput = () => {
            settings[key] = key === 'side' ? input.value :
                input.value && input.validity.valid ? Number(input.value) : null;
        };
        label.append(input);
        form.append(label);
    }
    form.onsubmit = event => event.preventDefault();
}

// Selected arm, in the body's own frame (Z-up input). Segment directions are lines fitted
// through several joints, and the angles are median-filtered (see posture-geometry.js).
// Upper-arm flexion is measured against the trunk line, as RULA defines it: forward
// lean is handled by RULA's separate "gravity assisted / leaning" adjustment.
function armAngles(state, side) {
    const up = segment(state, TRUNK);
    const [left] = joints(state, ['left_shoulder']), [right] = joints(state, ['right_shoulder']);
    const upper = segment(state, UPPER_ARM(side)), lower = segment(state, FOREARM(side));
    if (!up || !left || !right || !upper || !lower) return null;
    const lateral = subtract(left, right);
    const across = unit(subtract(lateral, up.map(v => v * dot(lateral, up))));
    if (!across) return null;
    const forward = cross(across, up);
    return {
        flex: Math.atan2(dot(upper, forward), -dot(upper, up)) * 180 / Math.PI,
        bend: angleBetween(upper, lower),
    };
}

// -------- Experimental posture adjustments --------
// Each angle adds points linearly between its start and full thresholds.
function pointsFor(angle, rule) {
    const fraction = (angle - rule.startDegrees) / (rule.fullDegrees - rule.startDegrees);
    return rule.points * Math.max(0, Math.min(1, fraction));
}

function postureAngles(state, time) {
    const trunk = segment(state, TRUNK);
    const down = trunk?.map(value => -value);
    const angles = {
        back: angleBetween(trunk, [0, 0, 1]),
        left: angleBetween(segment(state, UPPER_ARM('left')), down),
        right: angleBetween(segment(state, UPPER_ARM('right')), down),
    };
    for (const key of Object.keys(angles)) {
        angles[key] = smooth('hybrid-' + key, time, angles[key], SMOOTHING_SECONDS);
    }
    return angles;
}

function displayHybrid(score, angles) {
    const weights = settings.hybrid;
    const valid = score && angles && Object.values(angles).every(Number.isFinite);
    let value = null;
    let detail = 'Waiting for trunk, both upper arms and valid worksheet inputs';
    if (valid) {
        const {back, left, right} = angles;
        const tilt = pointsFor(back, weights.back);
        const higher = pointsFor(Math.max(left, right), weights.higherArm);
        const other = pointsFor(Math.min(left, right), weights.otherArm);
        value = Math.min(7, score + tilt + higher + other);
        const side = left >= right ? 'Left' : 'Right';
        const opposite = left >= right ? 'Right' : 'Left';
        detail = `Worksheet ${score} · Back +${tilt.toFixed(2)} · ${side} arm +${higher.toFixed(2)} · ${opposite} arm +${other.toFixed(2)}`;
    }
    field('hybrid-value').textContent = value === null ? '— / 7' : value.toFixed(1) + ' / 7';
    field('hybrid').value = value ?? 0;
    field('hybrid-detail').textContent = detail;
    field('hybrid-card').dataset.level = Math.round(value);
}

// -------- Worksheet RULA --------
export function assess(state) {
    const {side} = settings;
    const time = state.pose.timestamp / 1e6;
    // Smooth each new frame once; a frame polled twice reuses the previous result.
    if (time !== lastTime || side !== smoothed.side) {
        const raw = armAngles(state, side);
        smoothed = {side,
            angles: postureAngles(state, time),
            flex: smooth('rula-flex-' + side, time, raw?.flex ?? null, SMOOTHING_SECONDS),
            bend: smooth('rula-bend-' + side, time, raw?.bend ?? null, SMOOTHING_SECONDS)};
        lastTime = time;
    }
    const {flex, bend} = smoothed;
    let score = null;
    let armAngle = null;
    let upperArmScore = null;
    let breakdown = '';
    if (Number.isFinite(flex) && Number.isFinite(bend)) {
        const [neutral,mid,high] = settings.upperArmDegrees;
        const arm = flex < -neutral ? 2 : flex <= neutral ? 1 : flex <= mid ? 2 : flex <= high ? 3 : 4;
        const forearm = bend >= settings.lowerArmMinDegrees && bend <= settings.lowerArmMaxDegrees ? 1 : 2;
        const s = settings;
        const valid = Object.keys(limits).every(k=>
            Number.isInteger(s[k]) && s[k]>=limits[k][0] && s[k]<=limits[k][1]);
        if (valid && Number.isFinite(flex) && Number.isFinite(bend)) {
            const upperArm = Math.max(1, Math.min(6, arm + s.armAdjustment));
            armAngle = flex;
            upperArmScore = upperArm;
            const a = lookup(tables.TABLE_A, [upperArm, forearm + s.forearmAdjustment, s.wrist, s.twist]);
            const b = lookup(tables.TABLE_B, [s.neck, s.trunk, s.legs]);
            const armTotal = a + s.armMuscle + s.armLoad;
            const bodyTotal = b + s.bodyMuscle + s.bodyLoad;
            const row = Math.min(8, armTotal), column = Math.min(7, bodyTotal);
            score = lookup(tables.TABLE_C, [row, column]);
            breakdown = `Table A (upper arm ${upperArm}, elbow ${forearm + s.forearmAdjustment}, wrist ${s.wrist}, twist ${s.twist}) = ${a}. With muscle ${s.armMuscle} and load ${s.armLoad}, arm total = ${armTotal}. `
                + `Table B (neck ${s.neck}, trunk ${s.trunk}, legs ${s.legs}) = ${b}. With muscle ${s.bodyMuscle} and load ${s.bodyLoad}, body total = ${bodyTotal}. `
                + `Table C row ${row}, column ${column} gives ${score}/7.`;
        }
    }
    displayHybrid(score, smoothed.angles);
    field('rula-value').textContent = score ? score + ' / 7' : '— / 7';
    field('rula-detail').textContent = score
        ? side.toUpperCase() + ' ARM · ' + Math.round(armAngle) + '° flexion · upper-arm posture score ' + upperArmScore
            + ' · elbow ' + Math.round(bend) + '°'
        : 'Waiting for valid pose and assessment inputs';
    field('rula-breakdown').textContent = breakdown;
    field('rula-card').dataset.level = score || 0;
    field('rula').value = score || 0;
}
