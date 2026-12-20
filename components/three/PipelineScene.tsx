"use client";
"use no memo";
// Real-time 3D view of the knowledge pipeline: nine glass stages strung on a light path,
// data particles streaming between them, bloom on the emissive cores. Click a stage to select it.
import { Environment, Float, Html, Lightformer, MeshTransmissionMaterial, Sparkles } from "@react-three/drei";
import { Canvas, type ThreeEvent, useFrame, useThree } from "@react-three/fiber";
import { Bloom, EffectComposer, Vignette } from "@react-three/postprocessing";
import { useTheme } from "next-themes";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";

export type SceneStage = { id: string; n: number; name: string; short: string; kind: "action" | "raw" | "auto" };

const KIND_COLOR: Record<SceneStage["kind"], string> = { action: "#ff7a45", raw: "#a78bfa", auto: "#38bdf8" };
const PARTICLES = 520;

function useCurve(count: number) {
  return useMemo(() => {
    const pts = Array.from({ length: count }, (_, i) => {
      const t = i / (count - 1);
      return new THREE.Vector3((t - 0.5) * 14.5, Math.sin(t * Math.PI * 2) * 0.9, Math.cos(t * Math.PI * 1.6) * 1.6 - 0.8);
    });
    return new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.5);
  }, [count]);
}

function Path({ curve, light }: { curve: THREE.CatmullRomCurve3; light: boolean }) {
  const geo = useMemo(() => new THREE.TubeGeometry(curve, 400, 0.018, 8, false), [curve]);
  return (
    <mesh geometry={geo}>
      <meshBasicMaterial color={light ? new THREE.Color("#c2410c") : new THREE.Color("#ffb27a").multiplyScalar(1.2)} transparent opacity={light ? 0.7 : 0.55} toneMapped={false} />
    </mesh>
  );
}

function Flow({ curve, speed }: { curve: THREE.CatmullRomCurve3; speed: number }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const seeds = useMemo(
    () =>
      Array.from({ length: PARTICLES }, () => ({
        o: Math.random(),
        s: 0.6 + Math.random() * 0.8,
        j: new THREE.Vector3().randomDirection().multiplyScalar(0.05 + Math.random() * 0.18),
      })),
    [],
  );
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const pos = useMemo(() => new THREE.Vector3(), []);
  useEffect(() => {
    const m = ref.current;
    if (!m) return;
    const a = new THREE.Color("#ff7a45"),
      b = new THREE.Color("#8b9cff"),
      c = new THREE.Color("#38bdf8"),
      tmp = new THREE.Color();
    seeds.forEach((_sd, i) => {
      const k = i / PARTICLES;
      tmp
        .copy(k < 0.5 ? a : b)
        .lerp(k < 0.5 ? b : c, (k % 0.5) * 2)
        .multiplyScalar(2.2);
      m.setColorAt(i, tmp);
    });
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
  }, [seeds]);
  useFrame(({ clock }) => {
    const m = ref.current;
    if (!m) return;
    const t0 = clock.elapsedTime * 0.035 * speed;
    seeds.forEach((sd, i) => {
      const t = (sd.o + t0 * sd.s) % 1;
      curve.getPointAt(t, pos).add(sd.j);
      dummy.position.copy(pos);
      const sc = 0.6 + Math.sin((t + sd.o) * Math.PI * 8) * 0.25;
      dummy.scale.setScalar(sc);
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
    });
    m.instanceMatrix.needsUpdate = true;
  });
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, PARTICLES]} frustumCulled={false}>
      <sphereGeometry args={[0.035, 8, 8]} />
      <meshBasicMaterial toneMapped={false} />
    </instancedMesh>
  );
}

function Stage({
  s,
  position,
  selected,
  running,
  onSelect,
  labels,
}: {
  s: SceneStage;
  position: THREE.Vector3;
  selected: boolean;
  running: boolean;
  onSelect: (id: string) => void;
  labels: boolean;
}) {
  const core = useRef<THREE.Mesh>(null);
  const ring = useRef<THREE.Mesh>(null);
  const [hover, setHover] = useState(false);
  const color = useMemo(() => new THREE.Color(KIND_COLOR[s.kind]), [s.kind]);
  useFrame(({ clock }, dt) => {
    const t = clock.elapsedTime;
    if (core.current) {
      core.current.rotation.x += dt * 0.6;
      core.current.rotation.y += dt * 0.9;
      const mat = core.current.material as THREE.MeshStandardMaterial;
      const base = selected ? 5 : hover ? 3.5 : 1.8;
      mat.emissiveIntensity = running ? base + Math.sin(t * 6) * 2.2 + 2 : base;
      const target = selected || hover ? 1.15 : 1;
      core.current.scale.lerp(new THREE.Vector3(target, target, target), 0.12);
    }
    if (ring.current) {
      ring.current.rotation.z += dt * (running ? 2.4 : 0.6);
      const target = selected ? 1 : 0.0001;
      ring.current.scale.lerp(new THREE.Vector3(target, target, target), 0.1);
    }
  });
  const click = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    onSelect(s.id);
  };
  return (
    <group position={position}>
      <Float speed={1.4} rotationIntensity={0.25} floatIntensity={0.5}>
        <mesh
          onClick={click}
          onPointerOver={(e) => {
            e.stopPropagation();
            setHover(true);
            document.body.style.cursor = "pointer";
          }}
          onPointerOut={() => {
            setHover(false);
            document.body.style.cursor = "";
          }}
        >
          <sphereGeometry args={[0.58, 64, 64]} />
          <MeshTransmissionMaterial
            transmissionSampler
            transmission={1}
            thickness={0.35}
            roughness={0}
            ior={1.22}
            chromaticAberration={0.12}
            anisotropy={0.1}
            distortion={0.15}
            distortionScale={0.3}
            temporalDistortion={0.08}
            envMapIntensity={0.55}
            attenuationColor={KIND_COLOR[s.kind]}
            attenuationDistance={2.5}
            color="#ffffff"
          />
        </mesh>
        <mesh ref={core}>
          <icosahedronGeometry args={[0.24, 1]} />
          <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2} flatShading toneMapped={false} />
        </mesh>
        <mesh ref={ring} rotation={[Math.PI / 2.4, 0, 0]}>
          <torusGeometry args={[0.86, 0.012, 8, 96]} />
          <meshBasicMaterial color={color.clone().multiplyScalar(3)} toneMapped={false} />
        </mesh>
        {s.kind === "raw" && (
          <mesh rotation={[Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.72, 0.006, 6, 64]} />
            <meshBasicMaterial color={color.clone().multiplyScalar(2)} toneMapped={false} transparent opacity={0.7} />
          </mesh>
        )}
      </Float>
      {labels && (
        <Html position={[0, -1.05, 0]} center distanceFactor={9} zIndexRange={[10, 0]} style={{ pointerEvents: "none" }}>
          <div className={`kh-stage-label ${selected ? "is-selected" : ""}`}>
            <span className="kh-stage-n">{String(s.n).padStart(2, "0")}</span>
            <span className="kh-stage-name">{s.name}</span>
            <span className="kh-stage-short">{s.short}</span>
          </div>
        </Html>
      )}
    </group>
  );
}

function Rig({ focusX }: { focusX: number }) {
  const { camera, pointer } = useThree();
  const target = useMemo(() => new THREE.Vector3(), []);
  useFrame(() => {
    camera.position.x = THREE.MathUtils.lerp(camera.position.x, focusX * 0.12 + pointer.x * 1.2, 0.04);
    camera.position.y = THREE.MathUtils.lerp(camera.position.y, 2.0 + pointer.y * 0.7, 0.04);
    target.set(focusX * 0.15, -0.35, -0.6);
    camera.lookAt(target);
    camera.updateMatrixWorld();
  });
  return null;
}

function Scene({ stages, selected, running, onSelect, reduced, light }: Props & { reduced: boolean; light: boolean }) {
  const curve = useCurve(stages.length);
  const points = useMemo(() => stages.map((_, i) => curve.getPoint(i / (stages.length - 1))), [curve, stages]);
  const focusX =
    points[
      Math.max(
        0,
        stages.findIndex((s) => s.id === selected),
      )
    ]?.x ?? 0;
  const speed = reduced ? 0 : running.length ? 3.2 : 1;
  // Mount the DOM labels one frame after the canvas: the first Html portal was dropped when
  // it mounted in the same commit as the canvas root.
  const [labels, setLabels] = useState(false);
  useEffect(() => {
    const id = requestAnimationFrame(() => setLabels(true));
    return () => cancelAnimationFrame(id);
  }, []);
  return (
    <>
      <color attach="background" args={[light ? "#f7f5f0" : "#0a0d14"]} />
      <fog attach="fog" args={[light ? "#f7f5f0" : "#0a0d14", 12, 26]} />
      <ambientLight intensity={light ? 0.9 : 0.25} />
      <directionalLight position={[4, 6, 5]} intensity={1.2} />
      <pointLight position={[-6, 2, 2]} intensity={12} color="#ff7a45" distance={12} />
      <pointLight position={[6, -1, 2]} intensity={12} color="#8b9cff" distance={12} />
      <Environment resolution={256}>
        <Lightformer form="rect" intensity={1.6} position={[0, 4, -6]} scale={[12, 2, 1]} color="#ffb27a" />
        <Lightformer form="rect" intensity={1} position={[-6, 0, 2]} rotation-y={Math.PI / 2} scale={[6, 2, 1]} color="#c4b5fd" />
        <Lightformer form="ring" intensity={1.2} position={[6, 2, 1]} scale={2} color="#5eead4" />
      </Environment>
      <Path curve={curve} light={light} />
      <Flow curve={curve} speed={speed} />
      {stages.map((s, i) => (
        <Stage key={s.id} s={s} position={points[i]} selected={s.id === selected} running={running.includes(s.id)} onSelect={onSelect} labels={labels} />
      ))}
      {!reduced && <Sparkles count={160} scale={[22, 7, 8]} size={1.6} speed={0.25} opacity={0.5} color={light ? "#3730a3" : "#e9edf5"} />}
      <Rig focusX={focusX} />
      <EffectComposer multisampling={0}>
        <Bloom mipmapBlur intensity={light ? 0.55 : 1.25} luminanceThreshold={1} luminanceSmoothing={0.2} radius={0.75} />
        <Vignette eskil={false} offset={0.18} darkness={light ? 0.25 : 0.85} />
      </EffectComposer>
    </>
  );
}

type Props = { stages: SceneStage[]; selected: string; running: string[]; onSelect: (id: string) => void };

export default function PipelineScene(props: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(true);
  const [reduced, setReduced] = useState(false);
  const { resolvedTheme } = useTheme();
  const light = resolvedTheme === "light";
  useEffect(() => {
    setReduced(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    const el = wrap.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.05 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <div ref={wrap} className="absolute inset-0">
      <Canvas
        frameloop={visible ? "always" : "never"}
        dpr={[1, 1.75]}
        camera={{ position: [0, 2.0, 12.5], fov: 40 }}
        gl={{ antialias: false, powerPreference: "high-performance" }}
        onPointerMissed={() => (document.body.style.cursor = "")}
      >
        <Scene {...props} reduced={reduced} light={light} />
      </Canvas>
    </div>
  );
}
