import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { useTheme } from "../../context/ThemeContext";

export function DecorativeElements() {
  const group1Ref = useRef();
  const group2Ref = useRef();
  const group3Ref = useRef();
  const { theme } = useTheme();

  useFrame(() => {
    if (group1Ref.current) {
      group1Ref.current.rotation.z += 0.002;
      group1Ref.current.position.y = Math.sin(Date.now() * 0.0008) * 0.15;
    }
    if (group2Ref.current) {
      group2Ref.current.rotation.x += 0.0015;
      group2Ref.current.position.y = Math.cos(Date.now() * 0.0009) * 0.15;
    }
    if (group3Ref.current) {
      group3Ref.current.rotation.z += 0.0025;
      group3Ref.current.position.y = Math.sin(Date.now() * 0.0007 + 2) * 0.15;
    }
  });

  const accentColor = theme === "dark" ? "#93c5fd" : "#60a5fa";

  return (
    <>
      {/* Floating Paper Sheet - Top Left */}
      <group ref={group1Ref} position={[-1.8, 1.2, 0]}>
        <mesh castShadow>
          <boxGeometry args={[0.4, 0.5, 0.02]} />
          <meshPhongMaterial
            color={theme === "dark" ? "#e5e7eb" : "#fafafa"}
            emissive={theme === "dark" ? "#d1d5db" : "#f3f4f6"}
            shininess={30}
          />
        </mesh>
        {/* Lines on paper */}
        <mesh position={[0, 0.1, 0.011]}>
          <boxGeometry args={[0.3, 0.02, 0.005]} />
          <meshPhongMaterial color={accentColor} opacity={0.6} transparent />
        </mesh>
        <mesh position={[0, -0.05, 0.011]}>
          <boxGeometry args={[0.3, 0.02, 0.005]} />
          <meshPhongMaterial color={accentColor} opacity={0.4} transparent />
        </mesh>
      </group>

      {/* Pencil-like Shape - Bottom Right */}
      <group ref={group2Ref} position={[1.9, -1.3, 0.5]}>
        <mesh castShadow>
          <cylinderGeometry args={[0.08, 0.08, 0.6, 16]} rotation={[Math.PI / 2, 0, 0]} />
          <meshPhongMaterial color={accentColor} shininess={50} />
        </mesh>
        {/* Pencil tip */}
        <mesh position={[0.3, 0, 0]} castShadow>
          <coneGeometry args={[0.05, 0.15, 16]} rotation={[0, 0, Math.PI / 2]} />
          <meshPhongMaterial color={theme === "dark" ? "#fbbf24" : "#f59e0b"} shininess={40} />
        </mesh>
      </group>

      {/* Star/Badge Shape - Top Right */}
      <group ref={group3Ref} position={[1.7, 1.4, 0.3]}>
        <mesh castShadow>
          <octahedronGeometry args={[0.25, 0]} />
          <meshPhongMaterial
            color={accentColor}
            emissive={theme === "dark" ? "#60a5fa" : "#3b82f6"}
            shininess={80}
          />
        </mesh>
      </group>
    </>
  );
}
