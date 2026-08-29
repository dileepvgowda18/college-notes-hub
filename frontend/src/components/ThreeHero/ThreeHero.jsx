import { useState, useEffect } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { PerspectiveCamera, Preload } from "@react-three/drei";
import { useTheme } from "../../context/ThemeContext";
import { Book } from "./Book";
import { Particles } from "./Particles";
import { DecorativeElements } from "./DecorativeElements";
import "./ThreeHero.css";

function ScrollCamera() {
  const { camera } = useThree();

  useFrame(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const scrollableHeight = document.documentElement.scrollHeight - window.innerHeight;
    const progress = scrollableHeight > 0 ? window.scrollY / scrollableHeight : 0;
    const targetY = progress * 0.35;
    const targetZ = 3.5 - progress * 0.25;

    camera.position.y += (targetY - camera.position.y) * 0.04;
    camera.position.z += (targetZ - camera.position.z) * 0.04;
    camera.lookAt(0, 0, 0);
  });

  return null;
}

export default function ThreeHero() {
  const [webGLSupported, setWebGLSupported] = useState(true);
  const { theme } = useTheme();

  useEffect(() => {
    const canvas = document.createElement("canvas");
    const isWebGLSupported =
      !!window.WebGLRenderingContext &&
      (canvas.getContext("webgl") || canvas.getContext("webgl2"));

    if (!isWebGLSupported) {
      setWebGLSupported(false);
    }
  }, []);

  if (!webGLSupported) {
    return (
      <div className="three-hero three-hero--fallback">
        <div className="three-hero__fallback-content">
          <div className="fallback-icon">📚</div>
          <p>Interactive 3D scene not available in your browser</p>
        </div>
      </div>
    );
  }

  const bgColorLight = "#eff6ff";
  const bgColorDark = "#0f172a";
  const bgColor = theme === "dark" ? bgColorDark : bgColorLight;

  return (
    <div className="three-hero">
      <Canvas
        className="three-hero__canvas"
        dpr={typeof window !== "undefined" && window.devicePixelRatio ? Math.min(window.devicePixelRatio, 2) : 1}
        gl={{
          antialias: true,
          alpha: true,
          powerPreference: "high-performance",
        }}
      >
        <color attach="background" args={[bgColor]} />
        <PerspectiveCamera makeDefault position={[0, 0, 3.5]} fov={45} />
        <ScrollCamera />

        {/* Lighting Setup */}
        <ambientLight intensity={0.5} />
        <hemisphereLight intensity={0.4} groundColor={theme === "dark" ? "#1e293b" : "#e0f2fe"} />
        <directionalLight position={[5, 5, 5]} intensity={1} castShadow shadow-mapSize-width={2048} shadow-mapSize-height={2048} shadow-camera-far={15} shadow-camera-left={-5} shadow-camera-right={5} shadow-camera-top={5} shadow-camera-bottom={-5} />
        <pointLight position={[-5, 3, 5]} intensity={0.4} color={theme === "dark" ? "#60a5fa" : "#3b82f6"} />

        {/* Scene Objects */}
        <Book />
        <Particles />
        <DecorativeElements />

        <Preload all />
      </Canvas>
    </div>
  );
}
