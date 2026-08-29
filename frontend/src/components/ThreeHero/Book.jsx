import { useRef, useState, useEffect } from "react";
import { useFrame } from "@react-three/fiber";
import { useTheme } from "../../context/ThemeContext";

export function Book() {
  const groupRef = useRef();
  const mouseRef = useRef({ x: 0, y: 0 });
  const targetRotation = useRef({ x: 0, y: 0 });
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);
  const { theme } = useTheme();

  useEffect(() => {
    const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    setPrefersReducedMotion(mediaQuery.matches);

    const handleChange = (e) => setPrefersReducedMotion(e.matches);
    mediaQuery.addEventListener("change", handleChange);
    return () => mediaQuery.removeEventListener("change", handleChange);
  }, []);

  useEffect(() => {
    const handleMouseMove = (e) => {
      const x = (e.clientX / window.innerWidth) * 2 - 1;
      const y = -(e.clientY / window.innerHeight) * 2 + 1;
      mouseRef.current = { x, y };
    };

    window.addEventListener("mousemove", handleMouseMove);
    return () => window.removeEventListener("mousemove", handleMouseMove);
  }, []);

  useFrame(() => {
    if (!groupRef.current) return;

    if (!prefersReducedMotion) {
      // Floating animation
      groupRef.current.position.y =
        Math.sin(Date.now() * 0.001) * 0.3;

      // Gentle rotation
      groupRef.current.rotation.x +=
        (targetRotation.current.x - groupRef.current.rotation.x) * 0.05;
      groupRef.current.rotation.y +=
        (targetRotation.current.y - groupRef.current.rotation.y) * 0.05;

      // Mouse interaction
      targetRotation.current.x = mouseRef.current.y * 0.3;
      targetRotation.current.y = mouseRef.current.x * 0.3;

      // Slow continuous rotation
      groupRef.current.rotation.y += 0.0003;
    }
  });

  const coverColor = theme === "dark" ? "#3b82f6" : "#2563eb";
  const pageColor = theme === "dark" ? "#f3f4f6" : "#fafafa";
  const spineColor = theme === "dark" ? "#1e40af" : "#1d4ed8";
  const edgeColor = theme === "dark" ? "#e5e7eb" : "#f0f0f0";

  return (
    <group ref={groupRef}>
      {/* Front Cover */}
      <mesh position={[0, 0, 0.35]} castShadow receiveShadow>
        <boxGeometry args={[1.2, 1.6, 0.08]} />
        <meshPhongMaterial color={coverColor} emissive={theme === "dark" ? "#1e3a8a" : "#1e1b4b"} shininess={60} />
      </mesh>

      {/* Back Cover */}
      <mesh position={[0, 0, -0.35]} castShadow receiveShadow>
        <boxGeometry args={[1.2, 1.6, 0.08]} />
        <meshPhongMaterial color={coverColor} emissive={theme === "dark" ? "#1e3a8a" : "#1e1b4b"} shininess={60} />
      </mesh>

      {/* Page Block */}
      <mesh position={[0, 0, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.15, 1.55, 0.65]} />
        <meshPhongMaterial color={pageColor} emissive={theme === "dark" ? "#9ca3af" : "#ffffff"} shininess={40} />
      </mesh>

      {/* Spine - Left */}
      <mesh position={[-0.6, 0, 0]} castShadow receiveShadow>
        <boxGeometry args={[0.06, 1.6, 0.65]} />
        <meshPhongMaterial color={spineColor} shininess={30} />
      </mesh>

      {/* Spine - Right */}
      <mesh position={[0.6, 0, 0]} castShadow receiveShadow>
        <boxGeometry args={[0.06, 1.6, 0.65]} />
        <meshPhongMaterial color={spineColor} shininess={30} />
      </mesh>

      {/* Top Edge */}
      <mesh position={[0, 0.8, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.2, 0.04, 0.65]} />
        <meshPhongMaterial color={edgeColor} shininess={20} />
      </mesh>

      {/* Bottom Edge */}
      <mesh position={[0, -0.8, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.2, 0.04, 0.65]} />
        <meshPhongMaterial color={edgeColor} shininess={20} />
      </mesh>

      {/* Decorative Line on Cover */}
      <mesh position={[0, 0.3, 0.36]} castShadow>
        <boxGeometry args={[0.6, 0.02, 0.01]} />
        <meshPhongMaterial color={theme === "dark" ? "#93c5fd" : "#93c5fd"} emissive={theme === "dark" ? "#60a5fa" : "#3b82f6"} shininess={80} />
      </mesh>

      {/* Small accent circle */}
      <mesh position={[0.35, -0.3, 0.36]} castShadow>
        <cylinderGeometry args={[0.08, 0.08, 0.01, 32]} />
        <meshPhongMaterial color={theme === "dark" ? "#93c5fd" : "#93c5fd"} emissive={theme === "dark" ? "#60a5fa" : "#3b82f6"} shininess={80} />
      </mesh>
    </group>
  );
}
