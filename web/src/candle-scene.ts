import {
  NeutralToneMapping, CanvasTexture, Color, CylinderGeometry, DirectionalLight, Fog, Group, HemisphereLight, Mesh,
  MeshPhysicalMaterial, MeshStandardMaterial, PCFShadowMap, PerspectiveCamera, PlaneGeometry, PMREMGenerator,
  RepeatWrapping, Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import type { Candle } from "./api";

const SHOWN = 30;
const STEP = 1.5;
const NEAR = 11; // the newest sessions, which the camera frames
const TALL = 5.4; // their height in the scene, so any market fits the same frame

function gridTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d")!;
  g.fillStyle = "#ffffff";
  g.fillRect(0, 0, 256, 256);
  g.strokeStyle = "rgba(20,30,140,.55)";
  g.lineWidth = 5;
  g.strokeRect(0, 0, 256, 256);
  const t = new CanvasTexture(c);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.repeat.set(34, 34);
  t.anisotropy = 8;
  t.colorSpace = SRGBColorSpace;
  return t;
}

/** Opaque in the middle, gone at the rim, so the floor melts into the page behind it. */
function fadeTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d")!;
  const r = g.createRadialGradient(128, 128, 20, 128, 128, 126);
  r.addColorStop(0, "#fff");
  r.addColorStop(1, "#000");
  g.fillStyle = r;
  g.fillRect(0, 0, 256, 256);
  return new CanvasTexture(c);
}

/** Nifty's last sessions as real objects in a lit room. Up days are gold, down days are blue. */
export function mountCandles(canvas: HTMLCanvasElement, all: Candle[], frozen: boolean) {
  const candles = all.slice(-SHOWN);
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.toneMapping = NeutralToneMapping;
  renderer.toneMappingExposure = 1.3;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;

  const scene = new Scene();
  const night = new Color("#1a34e6");
  scene.fog = new Fog(night, 22, 64);
  const pmrem = new PMREMGenerator(renderer);
  const env = pmrem.fromScene(new RoomEnvironment(), 0.04);
  scene.environment = env.texture;
  scene.environmentIntensity = 0.55;

  const camera = new PerspectiveCamera(34, 1, 0.1, 160);

  scene.add(new HemisphereLight("#7f95ff", "#0b1048", 1.1));
  const key = new DirectionalLight("#ffe2b0", 3.4);
  key.position.set(14, 24, 16);
  key.target.position.set(-14, 0, 0);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.radius = 6;
  key.shadow.bias = -0.0006;
  Object.assign(key.shadow.camera, { left: -42, right: 26, top: 26, bottom: -22, near: 1, far: 90 });
  scene.add(key, key.target);

  const grid = gridTexture(), fade = fadeTexture();
  const floor = new Mesh(new PlaneGeometry(140, 140),
    new MeshStandardMaterial({ color: "#1b37ff", map: grid, alphaMap: fade, transparent: true, roughness: 0.42, metalness: 0.1 }));
  floor.position.x = -10;
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const up = new MeshPhysicalMaterial({ color: "#ffb703", roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.12 });
  const down = new MeshPhysicalMaterial({ color: "#a9bbff", roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.12 });
  const wick = new MeshStandardMaterial({ color: "#fff3d6", roughness: 0.45 });

  const near = candles.slice(-NEAR);
  const low = Math.min(...near.map((c) => c[3])), high = Math.max(...near.map((c) => c[2]));
  const y = (p: number) => ((p - low) / (high - low) - 0.5) * TALL;
  floor.position.y = Math.max(Math.min(...candles.map((c) => y(c[3]))), -9) - 1.4;
  const row = new Group();
  const parts = candles.map(([, open, hi, lo, close], i) => {
    const g = new Group();
    const top = y(Math.max(open, close)), bottom = y(Math.min(open, close));
    const tall = Math.max(top - bottom, 0.5);
    const body = new Mesh(new RoundedBoxGeometry(1.12, tall, 1.12, 4, Math.min(0.17, tall / 2.2)), close >= open ? up : down);
    body.position.y = (top + bottom) / 2;
    const stick = new Mesh(new CylinderGeometry(0.085, 0.085, Math.max(y(hi) - y(lo), 0.4), 14), wick);
    stick.position.y = (y(hi) + y(lo)) / 2;
    body.castShadow = stick.castShadow = body.receiveShadow = true;
    g.add(body, stick);
    g.position.x = (i - candles.length + 1) * STEP;
    row.add(g);
    return g;
  });
  scene.add(row);

  const look = new Vector3(), pointer = { x: 0, y: 0, sx: 0, sy: 0 };
  const size = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, w < 700 ? 1.5 : 1.75));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w / h < 0.8 ? 46 : 34;
    // Slide the picture up so the candles stand clear of the headline.
    camera.setViewOffset(w, h, 0, h * (w / h < 0.8 ? 0.17 : 0.13), w, h);
    camera.updateProjectionMatrix();
  };

  const start = performance.now();
  const draw = (now: number) => {
    const t = frozen ? 20 : (now - start) / 1000;
    parts.forEach((g, i) => {
      const k = Math.min(Math.max((t - (parts.length - i) * 0.022) / 0.9, 0), 1);
      const eased = 1 - (1 - k) ** 4;
      g.scale.setScalar(Math.max(eased, 0.001));
      g.position.y = (1 - eased) * -2;
    });
    pointer.sx += (pointer.x - pointer.sx) * 0.05;
    pointer.sy += (pointer.y - pointer.sy) * 0.05;
    const sway = frozen ? 0 : Math.sin(t * 0.16) * 1.5;
    const narrow = camera.aspect < 0.8;
    camera.position.set((narrow ? 4 : 4.6) + sway + pointer.sx * 1.1, 2.4 - pointer.sy * 0.7, narrow ? 20 : 13.8);
    look.set((narrow ? -4.5 : -6.9) + sway * 0.4, 0, 0);
    camera.lookAt(look);
    renderer.render(scene, camera);
  };

  let frame = 0;
  const loop = (now: number) => { draw(now); frame = requestAnimationFrame(loop); };
  const move = (e: PointerEvent) => { pointer.x = (e.clientX / innerWidth) * 2 - 1; pointer.y = (e.clientY / innerHeight) * 2 - 1; };
  const ro = new ResizeObserver(() => { size(); draw(performance.now()); });
  const io = new IntersectionObserver(([e]) => {
    cancelAnimationFrame(frame);
    if (e.isIntersecting && !frozen) frame = requestAnimationFrame(loop);
  });
  size();
  draw(performance.now());
  ro.observe(canvas);
  io.observe(canvas);
  if (!frozen) addEventListener("pointermove", move, { passive: true });

  return () => {
    cancelAnimationFrame(frame);
    ro.disconnect();
    io.disconnect();
    removeEventListener("pointermove", move);
    scene.traverse((o) => { if (o instanceof Mesh) o.geometry.dispose(); });
    [up, down, wick, floor.material].forEach((m) => m.dispose());
    grid.dispose();
    fade.dispose();
    env.dispose();
    pmrem.dispose();
    renderer.dispose();
  };
}
