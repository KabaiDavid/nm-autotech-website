import * as THREE from 'three';

/**
 * Material library. Every part receives its own clones (see Part.ts) so
 * that opacity / highlight can be driven per component.
 */
export function createMaterials() {
  const std = (p: THREE.MeshPhysicalMaterialParameters) => new THREE.MeshPhysicalMaterial(p);
  return {
    // Gloss-black body plastics with a lacquer-like clearcoat.
    body: std({ color: 0x0a0b0d, roughness: 0.55, metalness: 0.1, clearcoat: 0.45, clearcoatRoughness: 0.42, envMapIntensity: 0.55 }),
    bodyMatte: std({ color: 0x15171a, roughness: 0.75, metalness: 0.05 }),
    seat: std({ color: 0x0b0c0d, roughness: 0.62, metalness: 0.0, sheen: 0.4, sheenRoughness: 0.6, sheenColor: new THREE.Color(0x3a3d42) }),
    frame: std({ color: 0x24282d, roughness: 0.38, metalness: 0.85, clearcoat: 0.4, clearcoatRoughness: 0.4 }),
    titanium: std({ color: 0x8d939a, roughness: 0.3, metalness: 1.0 }),
    alu: std({ color: 0xb4b9bf, roughness: 0.34, metalness: 1.0 }),
    castAlu: std({ color: 0x8c9198, roughness: 0.52, metalness: 0.95 }),
    polished: std({ color: 0xe1e4e8, roughness: 0.12, metalness: 1.0 }),
    darkSteel: std({ color: 0x3b3f45, roughness: 0.36, metalness: 0.95 }),
    blackSteel: std({ color: 0x1a1c1f, roughness: 0.45, metalness: 0.9 }),
    copper: std({ color: 0x9a6038, roughness: 0.32, metalness: 1.0 }),
    rubber: std({ color: 0x0c0d0e, roughness: 0.88, metalness: 0.0, side: THREE.DoubleSide }),
    polymer: std({ color: 0x1d2024, roughness: 0.6, metalness: 0.1 }),
    ceramic: std({ color: 0xd8d6d0, roughness: 0.35, metalness: 0.0 }),
    gasket: std({ color: 0x2b2f33, roughness: 0.55, metalness: 0.6 }),
    lens: std({ color: 0xffffff, roughness: 0.05, metalness: 0.0, emissive: new THREE.Color(0xe8eef5), emissiveIntensity: 1.6 }),
    heat: std({ color: 0x4a4540, roughness: 0.4, metalness: 0.95 }),
  };
}

export type Materials = ReturnType<typeof createMaterials>;
