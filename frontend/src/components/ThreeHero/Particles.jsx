import { useRef, useState, useEffect } from "react";
import { useFrame } from "@react-three/fiber";
import { useTheme } from "../../context/ThemeContext";

export function Particles() {
  const meshRef = useRef();
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);
  const { theme } = useTheme();

  useEffect(() => {
    const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    setPrefersReducedMotion(mediaQuery.matches);

    const handleChange = (e) => setPrefersReducedMotion(e.matches);
    mediaQuery.addEventListener("change", handleChange);
    return () => mediaQuery.removeEventListener("change", handleChange);
  }, []);

  // Create particle positions
  const particleCount = 40;
  const positions = new Float32Array(particleCount * 3);

  for (let i = 0; i < particleCount; i++) {
    const angle = Math.random() * Math.PI * 2;
    const distance = 2 + Math.random() * 1.5;
    const height = (Math.random() - 0.5) * 2;

    positions[i * 3] = Math.cos(angle) * distance;
    positions[i * 3 + 1] = height;
    positions[i * 3 + 2] = Math.sin(angle) * distance;
  }

  useFrame(() => {
    if (!meshRef.current || prefersReducedMotion) return;

    meshRef.current.rotation.x += 0.00005;
    meshRef.current.rotation.y += 0.0001;

    // Gentle floating effect on particles
    const positions = meshRef.current.geometry.attributes.position.array;
    for (let i = 0; i < positions.length; i += 3) {
      positions[i + 1] += Math.sin(Date.now() * 0.0001 + i * 0.1) * 0.0001;
    }
    meshRef.current.geometry.attributes.position.needsUpdate = true;
  });

  const particleColor = theme === "dark" ? "#60a5fa" : "#3b82f6";

  return (
    <points ref={meshRef}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" array={positions} count={particleCount} itemSize={3} />
      </bufferGeometry>
      <pointsMaterial size={0.08} color={particleColor} opacity={0.4} transparent />
    </points>
  );
}
