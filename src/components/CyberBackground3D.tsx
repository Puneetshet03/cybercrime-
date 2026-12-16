import { useEffect, useRef } from 'react';

export type CyberBackgroundVariant = 'landing' | 'auth' | 'workspace';

interface CyberBackground3DProps {
    variant?: CyberBackgroundVariant;
    className?: string;
}

interface Vec3 {
    x: number;
    y: number;
    z: number;
}

interface Projected {
    x: number;
    y: number;
    z: number;
    scale: number;
}

interface StarNode {
    pos: Vec3;
    vel: Vec3;
    size: number;
    hue: 'cyan' | 'blue' | 'purple' | 'emerald';
    phase: number;
}

interface GlobeNode {
    pos: Vec3;
    severity: 'normal' | 'elevated' | 'critical';
    pulseOffset: number;
}

interface ThreatArc {
    from: Vec3;
    to: Vec3;
    mid: Vec3;
    progress: number;
    speed: number;
    color: string;
    glow: string;
}

interface GridPulse {
    axis: 'x' | 'z';
    lane: number;
    t: number;
    speed: number;
    color: string;
}

function rotatePoint(p: Vec3, rx: number, ry: number, rz = 0): Vec3 {
    // Rotate around Y
    const cosY = Math.cos(ry);
    const sinY = Math.sin(ry);
    const x1 = p.x * cosY - p.z * sinY;
    const z1 = p.x * sinY + p.z * cosY;

    // Rotate around X
    const cosX = Math.cos(rx);
    const sinX = Math.sin(rx);
    const y2 = p.y * cosX - z1 * sinX;
    const z2 = p.y * sinX + z1 * cosX;

    if (rz === 0) {
        return { x: x1, y: y2, z: z2 };
    }

    // Rotate around Z
    const cosZ = Math.cos(rz);
    const sinZ = Math.sin(rz);
    return {
        x: x1 * cosZ - y2 * sinZ,
        y: x1 * sinZ + y2 * cosZ,
        z: z2,
    };
}

function projectPoint(
    p: Vec3,
    cx: number,
    cy: number,
    fov: number,
    cameraZ: number
): Projected | null {
    const zDepth = cameraZ + p.z;
    if (zDepth <= 25) return null;
    const scale = fov / zDepth;
    return {
        x: cx + p.x * scale,
        y: cy + p.y * scale,
        z: p.z,
        scale,
    };
}

function createIcosahedron(radius: number): { vertices: Vec3[]; edges: [number, number][] } {
    const phi = (1 + Math.sqrt(5)) / 2;
    const raw: [number, number, number][] = [
        [-1, phi, 0], [1, phi, 0], [-1, -phi, 0], [1, -phi, 0],
        [0, -1, phi], [0, 1, phi], [0, -1, -phi], [0, 1, -phi],
        [phi, 0, -1], [phi, 0, 1], [-phi, 0, -1], [-phi, 0, 1],
    ];

    const vertices = raw.map(([x, y, z]) => {
        const len = Math.hypot(x, y, z);
        return {
            x: (x / len) * radius,
            y: (y / len) * radius,
            z: (z / len) * radius,
        };
    });

    const edges: [number, number][] = [];
    const threshold = (2 / Math.hypot(1, phi)) * radius * 1.08;
    for (let i = 0; i < vertices.length; i++) {
        for (let j = i + 1; j < vertices.length; j++) {
            const d = Math.hypot(
                vertices[i].x - vertices[j].x,
                vertices[i].y - vertices[j].y,
                vertices[i].z - vertices[j].z
            );
            if (d <= threshold) {
                edges.push([i, j]);
            }
        }
    }
    return { vertices, edges };
}

function createSphereLattice(radius: number, count: number): GlobeNode[] {
    const nodes: GlobeNode[] = [];
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < count; i++) {
        const y = 1 - (i / (count - 1)) * 2;
        const r = Math.sqrt(Math.max(0, 1 - y * y));
        const theta = goldenAngle * i;
        const severity: GlobeNode['severity'] =
            i % 13 === 0 ? 'critical' : i % 5 === 0 ? 'elevated' : 'normal';
        nodes.push({
            pos: {
                x: Math.cos(theta) * r * radius,
                y: y * radius,
                z: Math.sin(theta) * r * radius,
            },
            severity,
            pulseOffset: (i * 0.73) % (Math.PI * 2),
        });
    }
    return nodes;
}

function createThreatArcs(nodes: GlobeNode[], radius: number, count: number): ThreatArc[] {
    const hotNodes = nodes.filter((n) => n.severity !== 'normal');
    const arcs: ThreatArc[] = [];
    const palette = [
        { color: 'rgba(56, 189, 248, 0.9)', glow: '#38bdf8' },
        { color: 'rgba(59, 130, 246, 0.9)', glow: '#3b82f6' },
        { color: 'rgba(96, 165, 250, 0.88)', glow: '#60a5fa' },
        { color: 'rgba(14, 165, 233, 0.88)', glow: '#0ea5e9' },
    ];

    for (let i = 0; i < count; i++) {
        const a = hotNodes[i % hotNodes.length].pos;
        const b = hotNodes[(i * 3 + 5) % hotNodes.length].pos;
        const midRaw = {
            x: (a.x + b.x) * 0.5,
            y: (a.y + b.y) * 0.5,
            z: (a.z + b.z) * 0.5,
        };
        const midLen = Math.hypot(midRaw.x, midRaw.y, midRaw.z) || 1;
        const arcHeight = radius * (1.32 + (i % 3) * 0.12);
        const mid = {
            x: (midRaw.x / midLen) * arcHeight,
            y: (midRaw.y / midLen) * arcHeight,
            z: (midRaw.z / midLen) * arcHeight,
        };
        const style = palette[i % palette.length];
        arcs.push({
            from: a,
            to: b,
            mid,
            progress: (i / count) % 1,
            speed: 0.22 + (i % 4) * 0.06,
            color: style.color,
            glow: style.glow,
        });
    }
    return arcs;
}

function evalQuadBezier(a: Vec3, m: Vec3, b: Vec3, t: number): Vec3 {
    const u = 1 - t;
    return {
        x: u * u * a.x + 2 * u * t * m.x + t * t * b.x,
        y: u * u * a.y + 2 * u * t * m.y + t * t * b.y,
        z: u * u * a.z + 2 * u * t * m.z + t * t * b.z,
    };
}

/**
 * Hardware-accelerated 3D cybersecurity background canvas.
 * Renders a 3D holographic threat globe, counter-rotating geodesic shield,
 * tilted orbital defense rings, animated threat-vector arcs, receding 3D cyber grid,
 * and a depth-sorted 3D network constellation with smooth mouse-parallax camera control.
 */
export default function CyberBackground3D({
    variant = 'workspace',
    className = '',
}: CyberBackground3DProps) {
    const canvasRef = useRef<HTMLCanvasElement | null>(null);

    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const ctx = canvas.getContext('2d', { alpha: true });
        if (!ctx) return;

        const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

        let width = 0;
        let height = 0;
        let dpr = 1;

        const updateSize = () => {
            const parent = canvas.parentElement;
            width = parent ? parent.clientWidth : window.innerWidth;
            height = parent ? parent.clientHeight : window.innerHeight;
            dpr = Math.min(window.devicePixelRatio || 1, 2);
            canvas.width = Math.max(1, Math.floor(width * dpr));
            canvas.height = Math.max(1, Math.floor(height * dpr));
            canvas.style.width = `${width}px`;
            canvas.style.height = `${height}px`;
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        };

        updateSize();

        const globeRadius = variant === 'auth' ? 148 : variant === 'landing' ? 175 : 195;
        const innerShield = createIcosahedron(globeRadius * 0.64);
        const outerShield = createIcosahedron(globeRadius * 1.12);
        const globeNodes = createSphereLattice(globeRadius, variant === 'workspace' ? 76 : 96);
        const threatArcs = createThreatArcs(globeNodes, globeRadius, variant === 'workspace' ? 8 : 12);

        const starCount = variant === 'workspace' ? 54 : 72;
        const stars: StarNode[] = Array.from({ length: starCount }, (_, i) => {
            const hues: StarNode['hue'][] = ['cyan', 'blue', 'purple', 'emerald'];
            return {
                pos: {
                    x: (Math.sin(i * 19.37) * 0.95) * 680,
                    y: (Math.cos(i * 11.91) * 0.85) * 380,
                    z: -240 + ((i * 53) % 760),
                },
                vel: {
                    x: Math.sin(i * 3.1) * 6,
                    y: Math.cos(i * 2.7) * 4,
                    z: (i % 2 === 0 ? 1 : -1) * (4 + (i % 5) * 1.8),
                },
                size: 1.2 + (i % 4) * 0.55,
                hue: hues[i % hues.length],
                phase: i * 0.6,
            };
        });

        const gridPulses: GridPulse[] = Array.from({ length: 10 }, (_, i) => ({
            axis: i % 2 === 0 ? 'z' : 'x',
            lane: (i % 5) - 2,
            t: (i * 0.13) % 1,
            speed: 0.18 + (i % 3) * 0.09,
            color: i % 3 === 0 ? '#38bdf8' : i % 3 === 1 ? '#3b82f6' : '#60a5fa',
        }));

        const pointer = { x: 0, y: 0, targetX: 0, targetY: 0 };
        const onPointerMove = (e: PointerEvent) => {
            const nx = (e.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
            const ny = (e.clientY / Math.max(1, window.innerHeight)) * 2 - 1;
            pointer.targetX = nx;
            pointer.targetY = ny;
        };
        window.addEventListener('pointermove', onPointerMove, { passive: true });

        let resizeObserver: ResizeObserver | null = null;
        if (typeof ResizeObserver !== 'undefined' && canvas.parentElement) {
            resizeObserver = new ResizeObserver(updateSize);
            resizeObserver.observe(canvas.parentElement);
        }
        window.addEventListener('resize', updateSize);

        let rafId = 0;
        let lastTime = performance.now();
        let elapsed = 0;

        const drawFrame = (now: number) => {
            const rawDt = (now - lastTime) / 1000;
            lastTime = now;
            const dt = reducedMotion ? 0 : Math.min(Math.max(rawDt, 0), 0.05);
            elapsed += dt;

            // Smooth camera parallax
            pointer.x += (pointer.targetX - pointer.x) * 0.06;
            pointer.y += (pointer.targetY - pointer.y) * 0.06;

            ctx.clearRect(0, 0, width, height);

            const isCompact = width < 820;
            const fov = 620;
            const cameraZ = 620;

            // Determine 3D focal center based on page variant
            let globeCenterX = width * 0.5;
            let globeCenterY = height * 0.5;
            if (variant === 'landing') {
                globeCenterX = isCompact ? width * 0.5 : width * 0.72;
                globeCenterY = isCompact ? height * 0.62 : height * 0.43;
            } else if (variant === 'auth') {
                globeCenterX = width * 0.5;
                globeCenterY = height * 0.43;
            } else {
                globeCenterX = width * 0.78;
                globeCenterY = height * 0.56;
            }

            const parallaxX = pointer.x * (variant === 'workspace' ? 16 : 26);
            const parallaxY = pointer.y * (variant === 'workspace' ? 12 : 20);
            const cx = globeCenterX - parallaxX * 0.45;
            const cy = globeCenterY - parallaxY * 0.45;

            const globalAlpha = variant === 'workspace' ? 0.45 : variant === 'auth' ? 0.85 : 0.92;

            // 1. Volumetric atmospheric blue glow
            ctx.save();
            ctx.globalAlpha = globalAlpha;
            const coreGlow = ctx.createRadialGradient(cx, cy, 10, cx, cy, globeRadius * 2.6);
            coreGlow.addColorStop(0, 'rgba(56, 189, 248, 0.2)');
            coreGlow.addColorStop(0.35, 'rgba(37, 99, 235, 0.16)');
            coreGlow.addColorStop(0.7, 'rgba(29, 78, 216, 0.08)');
            coreGlow.addColorStop(1, 'rgba(5, 11, 24, 0)');
            ctx.fillStyle = coreGlow;
            ctx.fillRect(0, 0, width, height);

            // Secondary distant ambient glow
            const ambientX = variant === 'landing' ? width * 0.2 : width * 0.24;
            const ambientY = height * 0.24;
            const ambientGlow = ctx.createRadialGradient(
                ambientX + parallaxX * 0.3,
                ambientY + parallaxY * 0.3,
                0,
                ambientX,
                ambientY,
                Math.max(width, height) * 0.58
            );
            ambientGlow.addColorStop(0, 'rgba(37, 99, 235, 0.12)');
            ambientGlow.addColorStop(0.5, 'rgba(14, 165, 233, 0.06)');
            ambientGlow.addColorStop(1, 'rgba(5, 11, 24, 0)');
            ctx.fillStyle = ambientGlow;
            ctx.fillRect(0, 0, width, height);

            // 2. 3D Perspective Cyber-Terrain Grid Floor
            const floorY = variant === 'auth' ? height * 0.36 : variant === 'landing' ? 235 : 275;
            const gridCenterX = width * 0.5 - parallaxX * 0.8;
            const gridCenterY = height * 0.54 - parallaxY * 0.4;
            const gridSpan = 1100;
            const gridCols = 14;
            const gridRows = 12;
            const zNear = -220;
            const zFar = 920;
            const gridTiltX = 0.12 + pointer.y * 0.035;

            ctx.lineWidth = 1;
            // Longitudinal lines (receding into depth)
            for (let i = -gridCols / 2; i <= gridCols / 2; i++) {
                const xWorld = (i / (gridCols / 2)) * gridSpan;
                const pStart = rotatePoint({ x: xWorld, y: floorY, z: zNear }, gridTiltX, pointer.x * 0.05);
                const pEnd = rotatePoint({ x: xWorld, y: floorY, z: zFar }, gridTiltX, pointer.x * 0.05);
                const s1 = projectPoint(pStart, gridCenterX, gridCenterY, fov, cameraZ);
                const s2 = projectPoint(pEnd, gridCenterX, gridCenterY, fov, cameraZ);
                if (!s1 || !s2) continue;

                const grad = ctx.createLinearGradient(s1.x, s1.y, s2.x, s2.y);
                const isMajor = i % 2 === 0;
                const baseAlpha = (isMajor ? 0.22 : 0.1) * (variant === 'workspace' ? 0.72 : 1);
                grad.addColorStop(0, `rgba(34, 211, 238, ${baseAlpha})`);
                grad.addColorStop(0.65, `rgba(59, 130, 246, ${baseAlpha * 0.45})`);
                grad.addColorStop(1, 'rgba(8, 13, 27, 0)');
                ctx.strokeStyle = grad;
                ctx.beginPath();
                ctx.moveTo(s1.x, s1.y);
                ctx.lineTo(s2.x, s2.y);
                ctx.stroke();
            }

            // Latitudinal lines (scrolling smoothly toward viewer)
            const scrollOffset = (elapsed * 75) % ((zFar - zNear) / gridRows);
            for (let r = 0; r <= gridRows; r++) {
                const zWorld = zNear + r * ((zFar - zNear) / gridRows) - scrollOffset;
                if (zWorld < zNear) continue;
                const depthFade = Math.max(0, 1 - (zWorld - zNear) / (zFar - zNear));
                const pLeft = rotatePoint({ x: -gridSpan, y: floorY, z: zWorld }, gridTiltX, pointer.x * 0.05);
                const pRight = rotatePoint({ x: gridSpan, y: floorY, z: zWorld }, gridTiltX, pointer.x * 0.05);
                const s1 = projectPoint(pLeft, gridCenterX, gridCenterY, fov, cameraZ);
                const s2 = projectPoint(pRight, gridCenterX, gridCenterY, fov, cameraZ);
                if (!s1 || !s2) continue;

                ctx.strokeStyle = `rgba(56, 189, 248, ${(depthFade * 0.18 * (variant === 'workspace' ? 0.75 : 1)).toFixed(3)})`;
                ctx.beginPath();
                ctx.moveTo(s1.x, s1.y);
                ctx.lineTo(s2.x, s2.y);
                ctx.stroke();
            }

            // High-speed 3D grid data pulses
            ctx.globalCompositeOperation = 'lighter';
            for (const pulse of gridPulses) {
                pulse.t = (pulse.t + dt * pulse.speed) % 1;
                const laneCoord = (pulse.lane / 3) * (gridSpan * 0.7);
                const zPos =
                    pulse.axis === 'z'
                        ? zNear + pulse.t * (zFar - zNear)
                        : zNear + ((pulse.lane + 3) / 6) * (zFar - zNear);
                const xPos =
                    pulse.axis === 'x'
                        ? -gridSpan + pulse.t * gridSpan * 2
                        : laneCoord;
                const p3d = rotatePoint({ x: xPos, y: floorY, z: zPos }, gridTiltX, pointer.x * 0.05);
                const sp = projectPoint(p3d, gridCenterX, gridCenterY, fov, cameraZ);
                if (!sp) continue;

                const fade = Math.sin(pulse.t * Math.PI) * (variant === 'workspace' ? 0.5 : 0.9);
                const r = Math.max(1.5, 4.2 * sp.scale);
                const pg = ctx.createRadialGradient(sp.x, sp.y, 0, sp.x, sp.y, r * 4);
                pg.addColorStop(0, `rgba(255,255,255,${fade})`);
                pg.addColorStop(0.35, pulse.color);
                pg.addColorStop(1, 'rgba(0,0,0,0)');
                ctx.fillStyle = pg;
                ctx.beginPath();
                ctx.arc(sp.x, sp.y, r * 4, 0, Math.PI * 2);
                ctx.fill();
            }
            ctx.globalCompositeOperation = 'source-over';

            // 3. 3D Floating Cyber Constellation
            const projectedStars: { s: Projected; node: StarNode }[] = [];
            for (const node of stars) {
                node.pos.x += node.vel.x * dt;
                node.pos.y += node.vel.y * dt;
                node.pos.z += node.vel.z * dt;

                if (node.pos.x > 680 || node.pos.x < -680) node.vel.x *= -1;
                if (node.pos.y > 380 || node.pos.y < -380) node.vel.y *= -1;
                if (node.pos.z > 520 || node.pos.z < -240) node.vel.z *= -1;

                const rotated = rotatePoint(
                    node.pos,
                    pointer.y * 0.08,
                    pointer.x * 0.1 + elapsed * 0.02
                );
                const sp = projectPoint(rotated, width * 0.5, height * 0.5, fov, cameraZ);
                if (sp && sp.x > -60 && sp.x < width + 60 && sp.y > -60 && sp.y < height + 60) {
                    projectedStars.push({ s: sp, node });
                }
            }

            // Connect nearby 3D nodes
            ctx.lineWidth = 0.85;
            for (let i = 0; i < projectedStars.length; i++) {
                for (let j = i + 1; j < projectedStars.length; j++) {
                    const a = projectedStars[i];
                    const b = projectedStars[j];
                    const dist3d = Math.hypot(
                        a.node.pos.x - b.node.pos.x,
                        a.node.pos.y - b.node.pos.y,
                        a.node.pos.z - b.node.pos.z
                    );
                    if (dist3d < 210) {
                        const alpha = (1 - dist3d / 210) * (variant === 'workspace' ? 0.16 : 0.22);
                        ctx.strokeStyle = `rgba(56, 189, 248, ${alpha.toFixed(3)})`;
                        ctx.beginPath();
                        ctx.moveTo(a.s.x, a.s.y);
                        ctx.lineTo(b.s.x, b.s.y);
                        ctx.stroke();
                    }
                }
            }

            for (const { s, node } of projectedStars) {
                const twinkle = 0.55 + 0.45 * Math.sin(elapsed * 2.1 + node.phase);
                const alpha = Math.min(0.85, s.scale * 0.65 * twinkle);
                const colorMap = {
                    cyan: `rgba(34, 211, 238, ${alpha})`,
                    blue: `rgba(96, 165, 250, ${alpha})`,
                    purple: `rgba(167, 139, 250, ${alpha})`,
                    emerald: `rgba(52, 211, 153, ${alpha})`,
                };
                ctx.fillStyle = colorMap[node.hue];
                ctx.beginPath();
                ctx.arc(s.x, s.y, Math.max(0.8, node.size * s.scale), 0, Math.PI * 2);
                ctx.fill();
            }

            // 4. 3D Holographic Cyber Globe & Geodesic Shield Core
            const rotY = elapsed * 0.24 + pointer.x * 0.42;
            const rotX = 0.26 + Math.sin(elapsed * 0.35) * 0.08 + pointer.y * 0.28;

            // Latitude & Longitude Sphere Wireframe Rings
            const latAngles = [-0.85, -0.45, 0, 0.45, 0.85];
            ctx.lineWidth = 1;
            for (const lat of latAngles) {
                const ringR = Math.cos(lat) * globeRadius;
                const ringY = Math.sin(lat) * globeRadius;
                const segs = 40;
                for (let k = 0; k < segs; k++) {
                    const a0 = (k / segs) * Math.PI * 2;
                    const a1 = ((k + 1) / segs) * Math.PI * 2;
                    const p0 = rotatePoint(
                        { x: Math.cos(a0) * ringR, y: ringY, z: Math.sin(a0) * ringR },
                        rotX,
                        rotY
                    );
                    const p1 = rotatePoint(
                        { x: Math.cos(a1) * ringR, y: ringY, z: Math.sin(a1) * ringR },
                        rotX,
                        rotY
                    );
                    const s0 = projectPoint(p0, cx, cy, fov, cameraZ);
                    const s1 = projectPoint(p1, cx, cy, fov, cameraZ);
                    if (!s0 || !s1) continue;
                    const front = (p0.z + p1.z) * 0.5 < 0;
                    const alpha = (front ? 0.24 : 0.06) * (variant === 'workspace' ? 0.72 : 1);
                    ctx.strokeStyle = `rgba(56, 189, 248, ${alpha})`;
                    ctx.beginPath();
                    ctx.moveTo(s0.x, s0.y);
                    ctx.lineTo(s1.x, s1.y);
                    ctx.stroke();
                }
            }

            const lonCount = 6;
            for (let l = 0; l < lonCount; l++) {
                const lon = (l / lonCount) * Math.PI;
                const segs = 36;
                for (let k = 0; k < segs; k++) {
                    const t0 = (k / segs) * Math.PI * 2;
                    const t1 = ((k + 1) / segs) * Math.PI * 2;
                    const p0 = rotatePoint(
                        {
                            x: Math.cos(t0) * Math.cos(lon) * globeRadius,
                            y: Math.sin(t0) * globeRadius,
                            z: Math.cos(t0) * Math.sin(lon) * globeRadius,
                        },
                        rotX,
                        rotY
                    );
                    const p1 = rotatePoint(
                        {
                            x: Math.cos(t1) * Math.cos(lon) * globeRadius,
                            y: Math.sin(t1) * globeRadius,
                            z: Math.cos(t1) * Math.sin(lon) * globeRadius,
                        },
                        rotX,
                        rotY
                    );
                    const s0 = projectPoint(p0, cx, cy, fov, cameraZ);
                    const s1 = projectPoint(p1, cx, cy, fov, cameraZ);
                    if (!s0 || !s1) continue;
                    const front = (p0.z + p1.z) * 0.5 < 0;
                    const alpha = (front ? 0.18 : 0.045) * (variant === 'workspace' ? 0.7 : 1);
                    ctx.strokeStyle = `rgba(96, 165, 250, ${alpha})`;
                    ctx.beginPath();
                    ctx.moveTo(s0.x, s0.y);
                    ctx.lineTo(s1.x, s1.y);
                    ctx.stroke();
                }
            }

            // Counter-rotating Inner & Outer Geodesic Shield Polyhedra
            const drawPolyhedron = (
                poly: { vertices: Vec3[]; edges: [number, number][] },
                rx: number,
                ry: number,
                rz: number,
                baseRgb: string,
                lineWidth: number,
                alphaScale: number
            ) => {
                const rotated = poly.vertices.map((v) => rotatePoint(v, rx, ry, rz));
                const projected = rotated.map((v) => projectPoint(v, cx, cy, fov, cameraZ));

                ctx.lineWidth = lineWidth;
                for (const [i, j] of poly.edges) {
                    const a = projected[i];
                    const b = projected[j];
                    if (!a || !b) continue;
                    const avgZ = (rotated[i].z + rotated[j].z) * 0.5;
                    const avgY = (rotated[i].y + rotated[j].y) * 0.5;
                    // Specular directional highlight from top-left-front
                    const depthFactor = Math.max(0.18, Math.min(1, 0.62 - avgZ / (globeRadius * 2.2)));
                    const specular = avgY < 0 ? 1.2 : 0.85;
                    const alpha = Math.min(0.85, depthFactor * specular * alphaScale);
                    ctx.strokeStyle = `rgba(${baseRgb}, ${alpha.toFixed(3)})`;
                    ctx.beginPath();
                    ctx.moveTo(a.x, a.y);
                    ctx.lineTo(b.x, b.y);
                    ctx.stroke();
                }

                // Glowing vertices
                for (let i = 0; i < rotated.length; i++) {
                    const p = projected[i];
                    if (!p) continue;
                    const front = rotated[i].z < 0;
                    ctx.fillStyle = `rgba(${baseRgb}, ${(front ? 0.85 : 0.25) * alphaScale})`;
                    ctx.beginPath();
                    ctx.arc(p.x, p.y, front ? 2.4 * p.scale : 1.3 * p.scale, 0, Math.PI * 2);
                    ctx.fill();
                }
            };

            drawPolyhedron(
                innerShield,
                -rotX * 0.8,
                -elapsed * 0.42 + pointer.x * 0.3,
                elapsed * 0.14,
                '56, 189, 248',
                1.35,
                variant === 'workspace' ? 0.45 : 0.78
            );

            drawPolyhedron(
                outerShield,
                rotX * 0.7,
                elapsed * 0.16 + pointer.x * 0.22,
                -elapsed * 0.08,
                '59, 130, 246',
                0.9,
                variant === 'workspace' ? 0.28 : 0.44
            );

            // Tilted Orbital Security Rings with Scanning Satellites
            const orbitals = [
                { r: globeRadius * 1.32, rx: 1.18, rz: 0.34, speed: 0.55, color: '34, 211, 238' },
                { r: globeRadius * 1.48, rx: 1.35, rz: -0.48, speed: -0.38, color: '96, 165, 250' },
            ];
            for (const orb of orbitals) {
                const segs = 56;
                ctx.lineWidth = 1;
                for (let k = 0; k < segs; k++) {
                    const a0 = (k / segs) * Math.PI * 2;
                    const a1 = ((k + 1) / segs) * Math.PI * 2;
                    const p0 = rotatePoint(
                        { x: Math.cos(a0) * orb.r, y: 0, z: Math.sin(a0) * orb.r },
                        orb.rx + pointer.y * 0.15,
                        rotY * 0.35,
                        orb.rz
                    );
                    const p1 = rotatePoint(
                        { x: Math.cos(a1) * orb.r, y: 0, z: Math.sin(a1) * orb.r },
                        orb.rx + pointer.y * 0.15,
                        rotY * 0.35,
                        orb.rz
                    );
                    const s0 = projectPoint(p0, cx, cy, fov, cameraZ);
                    const s1 = projectPoint(p1, cx, cy, fov, cameraZ);
                    if (!s0 || !s1) continue;
                    const front = p0.z < 0;
                    const dashSkip = k % 4 === 0;
                    if (dashSkip) continue;
                    ctx.strokeStyle = `rgba(${orb.color}, ${(front ? 0.34 : 0.08) * (variant === 'workspace' ? 0.65 : 1)})`;
                    ctx.beginPath();
                    ctx.moveTo(s0.x, s0.y);
                    ctx.lineTo(s1.x, s1.y);
                    ctx.stroke();
                }

                // Orbiting scanner node
                const satAngle = elapsed * orb.speed;
                const satPos = rotatePoint(
                    { x: Math.cos(satAngle) * orb.r, y: 0, z: Math.sin(satAngle) * orb.r },
                    orb.rx + pointer.y * 0.15,
                    rotY * 0.35,
                    orb.rz
                );
                const satProj = projectPoint(satPos, cx, cy, fov, cameraZ);
                if (satProj) {
                    ctx.globalCompositeOperation = 'lighter';
                    const sg = ctx.createRadialGradient(
                        satProj.x,
                        satProj.y,
                        0,
                        satProj.x,
                        satProj.y,
                        12 * satProj.scale
                    );
                    sg.addColorStop(0, `rgba(255, 255, 255, ${variant === 'workspace' ? 0.6 : 0.95})`);
                    sg.addColorStop(0.4, `rgba(${orb.color}, 0.75)`);
                    sg.addColorStop(1, 'rgba(0, 0, 0, 0)');
                    ctx.fillStyle = sg;
                    ctx.beginPath();
                    ctx.arc(satProj.x, satProj.y, 12 * satProj.scale, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.globalCompositeOperation = 'source-over';
                }
            }

            // Globe Surface Nodes (sorted back-to-front)
            const sortedNodes = globeNodes
                .map((n) => {
                    const r = rotatePoint(n.pos, rotX, rotY);
                    const p = projectPoint(r, cx, cy, fov, cameraZ);
                    return { n, r, p };
                })
                .filter((item): item is { n: GlobeNode; r: Vec3; p: Projected } => item.p !== null)
                .sort((a, b) => b.r.z - a.r.z);

            for (const { n, r, p } of sortedNodes) {
                const frontFactor = Math.max(0.15, Math.min(1, 0.58 - r.z / (globeRadius * 1.9)));
                const pulse = 0.6 + 0.4 * Math.sin(elapsed * 3.2 + n.pulseOffset);

                if (n.severity === 'critical') {
                    const rad = (2.6 + pulse * 1.4) * p.scale;
                    ctx.fillStyle = `rgba(251, 113, 133, ${(frontFactor * 0.95).toFixed(3)})`;
                    ctx.beginPath();
                    ctx.arc(p.x, p.y, rad, 0, Math.PI * 2);
                    ctx.fill();

                    if (r.z < 30) {
                        const ringR = (5 + ((elapsed * 14 + n.pulseOffset * 4) % 14)) * p.scale;
                        const ringAlpha = Math.max(0, 1 - ringR / (19 * p.scale)) * frontFactor * 0.7;
                        ctx.strokeStyle = `rgba(251, 113, 133, ${ringAlpha.toFixed(3)})`;
                        ctx.lineWidth = 1;
                        ctx.beginPath();
                        ctx.arc(p.x, p.y, ringR, 0, Math.PI * 2);
                        ctx.stroke();
                    }
                } else if (n.severity === 'elevated') {
                    ctx.fillStyle = `rgba(34, 211, 238, ${(frontFactor * 0.9).toFixed(3)})`;
                    ctx.beginPath();
                    ctx.arc(p.x, p.y, 2.2 * p.scale, 0, Math.PI * 2);
                    ctx.fill();
                } else {
                    ctx.fillStyle = `rgba(148, 163, 184, ${(frontFactor * 0.45).toFixed(3)})`;
                    ctx.beginPath();
                    ctx.arc(p.x, p.y, 1.3 * p.scale, 0, Math.PI * 2);
                    ctx.fill();
                }
            }

            // 5. 3D Threat-Vector Curved Arcs + Traveling Data Packets
            ctx.globalCompositeOperation = 'lighter';
            for (const arc of threatArcs) {
                arc.progress = (arc.progress + dt * arc.speed) % 1;
                const steps = 20;
                ctx.lineWidth = 1.15;
                for (let s = 0; s < steps; s++) {
                    const t0 = s / steps;
                    const t1 = (s + 1) / steps;
                    const p0 = rotatePoint(evalQuadBezier(arc.from, arc.mid, arc.to, t0), rotX, rotY);
                    const p1 = rotatePoint(evalQuadBezier(arc.from, arc.mid, arc.to, t1), rotX, rotY);
                    const s0 = projectPoint(p0, cx, cy, fov, cameraZ);
                    const s1 = projectPoint(p1, cx, cy, fov, cameraZ);
                    if (!s0 || !s1) continue;
                    const front = (p0.z + p1.z) * 0.5 < 25;
                    ctx.globalAlpha = (front ? 0.38 : 0.1) * (variant === 'workspace' ? 0.65 : 1);
                    ctx.strokeStyle = arc.glow;
                    ctx.beginPath();
                    ctx.moveTo(s0.x, s0.y);
                    ctx.lineTo(s1.x, s1.y);
                    ctx.stroke();
                }

                // Traveling glowing packet along the 3D Bezier arc
                const head3D = rotatePoint(
                    evalQuadBezier(arc.from, arc.mid, arc.to, arc.progress),
                    rotX,
                    rotY
                );
                const head2D = projectPoint(head3D, cx, cy, fov, cameraZ);
                if (head2D) {
                    const front = head3D.z < 35;
                    ctx.globalAlpha = (front ? 0.95 : 0.3) * (variant === 'workspace' ? 0.72 : 1);
                    const pg = ctx.createRadialGradient(
                        head2D.x,
                        head2D.y,
                        0,
                        head2D.x,
                        head2D.y,
                        9 * head2D.scale
                    );
                    pg.addColorStop(0, '#ffffff');
                    pg.addColorStop(0.35, arc.glow);
                    pg.addColorStop(1, 'rgba(0,0,0,0)');
                    ctx.fillStyle = pg;
                    ctx.beginPath();
                    ctx.arc(head2D.x, head2D.y, 9 * head2D.scale, 0, Math.PI * 2);
                    ctx.fill();
                }
            }
            ctx.globalCompositeOperation = 'source-over';
            ctx.restore();

            if (!reducedMotion && !document.hidden) {
                rafId = requestAnimationFrame(drawFrame);
            }
        };

        const handleVisibility = () => {
            if (!document.hidden && !reducedMotion) {
                lastTime = performance.now();
                cancelAnimationFrame(rafId);
                rafId = requestAnimationFrame(drawFrame);
            } else {
                cancelAnimationFrame(rafId);
            }
        };

        document.addEventListener('visibilitychange', handleVisibility);
        rafId = requestAnimationFrame(drawFrame);

        return () => {
            cancelAnimationFrame(rafId);
            window.removeEventListener('pointermove', onPointerMove);
            window.removeEventListener('resize', updateSize);
            document.removeEventListener('visibilitychange', handleVisibility);
            resizeObserver?.disconnect();
        };
    }, [variant]);

    return (
        <canvas
            ref={canvasRef}
            className={`cyber-bg-3d cyber-bg-3d--${variant} ${className}`.trim()}
            aria-hidden="true"
        />
    );
}
