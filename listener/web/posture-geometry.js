// Robust segment directions and noise filtering, shared by posture warnings and RULA.
//
// Two joints close together give a noisy direction: a few millimetres of tracking error
// turn into many degrees. So every segment is a straight line fitted through all of its
// joints (least squares), and every angle is median-filtered over a short time window,
// so brief spikes count as measurement error, not posture.

// Joint names along each segment, from root to tip. Names missing from a skeleton are
// skipped, so the same lists work for the simulator and for Captury Live.
export const TRUNK = ['pelvis', 'spine', 'spine1', 'spine2', 'chest', 'spine4', 'neck'];
export const WHOLE_ARM = side => [side + '_shoulder', side + '_upper_arm_twist', side + '_elbow',
                                  side + '_forearm_twist', side + '_wrist'];
export const UPPER_ARM = side => [side + '_shoulder', side + '_upper_arm_twist', side + '_elbow'];
export const FOREARM = side => [side + '_elbow', side + '_forearm_twist', side + '_wrist'];

export const subtract = (a, b) => a.map((v, i) => v - b[i]);
export const dot = (a, b) => a.reduce((sum, v, i) => sum + v * b[i], 0);
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const unit = a => {
    const length = Math.hypot(...a);
    return length ? a.map(v => v / length) : null;
};

export function angleBetween(a, b) {
    const ua = a && unit(a), ub = b && unit(b);
    if (!ua || !ub) return null;
    return Math.acos(Math.max(-1, Math.min(1, dot(ua, ub)))) * 180 / Math.PI;
}

export function joints(state, names) {
    const points = [];
    for (const name of names) {
        const index = state.names?.indexOf(name) ?? -1;
        const point = index >= 0 ? state.pose?.transforms[index]?.translation : null;
        if (point?.length === 3 && point.every(Number.isFinite)) points.push(point);
    }
    return points;
}

// Unit direction of the best-fit line through the points, pointing from the first
// point towards the last. Null when fewer than two points are available.
export function fitDirection(points) {
    if (points.length < 2) return null;
    const mean = [0, 1, 2].map(i => points.reduce((sum, p) => sum + p[i], 0) / points.length);
    const centred = points.map(p => subtract(p, mean));
    const covariance = [0, 1, 2].map(i => [0, 1, 2].map(j => centred.reduce((sum, p) => sum + p[i] * p[j], 0)));
    const ends = subtract(points[points.length - 1], points[0]);
    let direction = unit(ends);
    if (!direction) return null;
    // Power iteration for the principal axis, starting from the end-to-end direction.
    for (let step = 0; step < 30; step++) {
        const next = unit(covariance.map(row => dot(row, direction)));
        if (!next) break;
        direction = next;
    }
    return dot(direction, ends) < 0 ? direction.map(v => -v) : direction;
}

export const segment = (state, names) => fitDirection(joints(state, names));

// Median over a sliding time window, one history per measurement key.
const histories = new Map();
export function smooth(key, time, value, windowSeconds) {
    if (!Number.isFinite(time) || value === null || !Number.isFinite(value)) {
        histories.delete(key);
        return null;
    }
    let history = histories.get(key);
    if (!history || time < history[history.length - 1][0]) histories.set(key, history = []);
    history.push([time, value]);
    while (history.length > 1 && history[0][0] < time - windowSeconds) history.shift();
    const sorted = history.map(entry => entry[1]).sort((a, b) => a - b);
    const middle = sorted.length >> 1;
    return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

export function resetSmoothing() {
    histories.clear();
}
