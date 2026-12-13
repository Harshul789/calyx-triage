import {
  AmbientLight, BufferGeometry, CatmullRomCurve3, Color, DirectionalLight, DoubleSide,
  Float32BufferAttribute, Group, LatheGeometry, LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial, MeshPhongMaterial,
  OrthographicCamera, PlaneGeometry, Quaternion, Scene, Vector2, ShaderMaterial, SphereGeometry, TubeGeometry, Vector3, WebGLRenderer,
} from "three";

const radians = degrees => degrees * Math.PI / 180;
const mix = (a, b, t) => a + (b - a) * t;
const smoothGrid = t => (1 - Math.cos(t * Math.PI)) / 2;

// Local petal dimensions in [azimuth, radial reach, lift, half width, bend, tip curl, cup] order.
const rings = [
  [[-24, 2.70, .05, 1.28, -.36, .30, .30], [38, 2.78, .45, 1.32, .32, .30, .30],
   [94, 2.62, 1.30, 1.16, .16, -.24, .36], [148, 2.30, 2.38, 1.06, -.12, -.30, .34],
   [-150, 2.34, 2.30, 1.06, .12, -.26, .34], [-92, 2.64, 1.10, 1.22, -.22, .12, .36]],
  [[8, 1.92, .72, .98, .16, .20, .42], [68, 1.92, 1.26, .92, -.10, -.20, .44],
   [128, 1.70, 2.06, .86, -.16, -.24, .42], [-162, 1.76, 2.16, .86, .16, -.20, .42],
   [-62, 1.92, .92, .96, -.20, .18, .42]],
  [[-40, 1.30, .52, .62, -.10, .06, .40], [44, 1.28, .56, .62, .12, .04, .40],
   [134, 1.04, 1.30, .58, -.10, -.18, .44], [-134, 1.04, 1.24, .58, .10, -.18, .44]],
];

function noise(index) {
  const value = Math.sin(index * 127.1 + 19.3) * 43758.5453;
  return value - Math.floor(value);
}

function petalPoint(t, u, dimensions, seed) {
  const [, reach, lift, width, drift, curl, cup] = dimensions;
  const belly = Math.max(0, Math.sin(Math.PI * t));
  const turn = Math.max(0, (t - .73) / .27);
  // Broad obovate petal: narrow claw at the base, widest about two thirds up, a blunt rounded tip with a soft ripple.
  const contour = Math.pow(Math.max(0, Math.sin(Math.PI * Math.pow(Math.max(t, 0), 1.6))), .58)
    * (1 + .05 * Math.sin(t * 15 + seed * 1.7) * t);
  const asymmetry = 1 + .14 * u * Math.sin(t * 3.2 + seed) + .045 * Math.cos(seed * 2.1 + t * 10);
  const rib = Math.min(1, Math.abs(u));
  return new Vector3(
    width * contour * u * asymmetry + drift * Math.sin(t * Math.PI * .83) + turn ** 2 * drift * .4,
    lift * (.31 * t + .69 * t ** 1.67) - (.16 + width * .25) * belly
      + cup * rib ** 1.9 * belly ** .64 + curl * turn ** 2
      + .095 * u * belly * Math.sin(t * 2.7 + seed),
    reach * (.57 * t + .43 * t ** 1.22) - .13 * rib ** 2 * belly
      - .19 * turn ** 2 * Math.sign(-curl)
      + .07 * u * belly * Math.cos(seed + t * 2),
  );
}

function geometryForPetal(dimensions, ring, seed) {
  const height = 40 - ring * 4;
  const width = 44 - ring * 6;
  const points = [], colours = [], triangles = [], ribs = [], crossMesh = [], border = [];
  const ink = new Color("#8a5cf0");
  const light = new Color(Math.cos(radians(dimensions[0])) < -.15 ? "#f1ebf8" : "#fcfafd");
  for (let row = 0; row <= height; row++) {
    for (let column = 0; column <= width; column++) {
      const y = row / height, x = column / width;
      const jitter = noise(seed * 121 + row * 41 + column);
      const t = smoothGrid(y) + (column && column < width ? (jitter - .5) * .015 * Math.sin(y * Math.PI) : 0);
      const u = smoothGrid(x) * 2 - 1 + (jitter - .5) * .043 * Math.sin(x * Math.PI) * Math.sin(y * Math.PI);
      points.push(petalPoint(t, u, dimensions, seed));
      const tint = light.clone().lerp(ink, (1 - t) ** 2.2 * (.5 + ring * .12));
      colours.push(tint.r, tint.g, tint.b);
    }
  }
  const position = (r, c) => r * (width + 1) + c;
  const edge = (list, a, b) => list.push(...points[a], ...points[b]);
  for (let r = 0; r <= height; r++) {
    for (let c = 0; c <= width; c++) {
      const a = position(r, c);
      if (r < height) edge(c === 0 || c === width ? border : ribs, a, position(r + 1, c));
      if (c < width && r > 0 && r < height) edge(crossMesh, a, position(r, c + 1));
      if (r === height || c === width) continue;
      const b = position(r, c + 1), d = position(r + 1, c), e = position(r + 1, c + 1);
      if ((r + c + seed) % 2) {
        triangles.push(a, b, d, b, e, d);
        edge(crossMesh, b, d);
      } else {
        triangles.push(a, b, e, a, e, d);
        edge(crossMesh, a, e);
      }
    }
  }
  const surface = new BufferGeometry();
  surface.setAttribute("position", new Float32BufferAttribute(points.flatMap(point => point.toArray()), 3));
  surface.setAttribute("color", new Float32BufferAttribute(colours, 3));
  surface.setIndex(triangles);
  return { surface, ribs, crossMesh, border };
}

function segments(points, color, opacity, fade = 0) {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(points, 3));
  const material = new LineBasicMaterial({ color, opacity, transparent: true, depthWrite: false });
  material.userData.baseOpacity = opacity; // full-size opacity; resize() fades the cross mesh when drawn small
  material.userData.fade = fade; // 0 keeps full strength, 1 fades fully with size
  return new LineSegments(geometry, material);
}

function petal(dimensions, ring, seed) {
  const [angle, reach, lift] = dimensions;
  const facing = new Group();
  facing.rotation.y = radians(angle);
  facing.position.set(.03, -.14 + ring * .08, -.01);
  const hinge = new Group();
  hinge.position.z = .12 + ring * .065;
  facing.add(hinge);
  const { surface, ribs, crossMesh, border } = geometryForPetal(dimensions, ring, seed);
  const fill = new Mesh(surface, new MeshBasicMaterial({
    vertexColors: true, side: DoubleSide, transparent: true, opacity: .64 + ring * .03,
    depthWrite: false, forceSinglePass: true,
  }));
  const wire = segments(ribs, "#040206", (.84 + ring * .04) * (.94 + noise(seed) * .06), .45);
  const cross = segments(crossMesh, "#0c0810", .15 + ring * .03, 1);
  const outline = segments(border, "#030104", 1);
  hinge.add(fill, cross, wire, outline);
  return {
    facing, hinge, layers: [fill, cross, wire, outline],
    depthPoint: new Vector3(0, lift * .48, reach * .62),
    pitch: -.77 - noise(seed + 2) * .36,
    twist: radians((noise(seed + 3) - .5) * 28),
    delay: (2 - ring) * .075 + noise(seed + 4) * .22,
  };
}

function stem(scene) {
  const curve = new CatmullRomCurve3([
    new Vector3(.03, -.16, .02), new Vector3(.33, -.78, -.13), new Vector3(.63, -1.52, -.17),
    new Vector3(.79, -2.25, -.21), new Vector3(.81, -3.05, -.24), new Vector3(.80, -3.65, -.19),
  ]);
  const lengthSegments = 54, radialSegments = 14, stride = radialSegments + 1;
  const geometry = new TubeGeometry(curve, lengthSegments, .085, radialSegments, false);
  const surface = new Mesh(geometry, new MeshBasicMaterial({ color: "#f8f6fa" }));
  const points = geometry.getAttribute("position");
  const fibers = [];
  const near = new Vector3(), far = new Vector3();
  for (let r = 0; r < lengthSegments; r++) {
    for (let c = 0; c < radialSegments; c++) {
      const i = r * stride + c;
      fibers.push(...near.fromBufferAttribute(points, i), ...far.fromBufferAttribute(points, i + stride));
    }
  }
  const wire = segments(fibers, "#07040a", .9);
  wire.renderOrder = 1;
  scene.add(surface, wire);

  const calyx = new Group();
  for (let seed = 1; seed <= 5; seed++) {
    const part = petal([seed * 73 + 9, .58 + noise(seed * 4) * .18, -.31, .17, .08, .14, .05], 3, seed);
    part.layers.forEach((layer, i) => { layer.renderOrder = 3 + seed * 4 + i; });
    calyx.add(part.facing);
  }
  calyx.position.y = -.11;
  scene.add(calyx);
}

function flowerCenter(parent, camera) {
  const group = new Group();
  group.position.set(.02, .25, -.06);
  // A luminous core: a violet sphere that brightens toward its centre, wrapped in a wide halo.
  const pollen = new Mesh(
    new SphereGeometry(.34, 40, 28),
    new ShaderMaterial({
      transparent: true, depthWrite: false,
      vertexShader: "varying vec3 n; varying vec3 v; void main(){n=normalize(normalMatrix*normal); vec4 p=modelViewMatrix*vec4(position,1.0); v=normalize(-p.xyz); gl_Position=projectionMatrix*p;}",
      fragmentShader: "varying vec3 n; varying vec3 v; void main(){float f=clamp(dot(n,v),0.0,1.0); vec3 rim=vec3(.34,.08,.84); vec3 core=vec3(.70,.50,1.0); gl_FragColor=vec4(mix(rim,core,pow(f,2.0)),.97);}",
    }),
  );
  pollen.scale.set(1, .92, .92);
  group.add(pollen);
  const glow = new Mesh(new PlaneGeometry(3.6, 3.6), new ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { strength: { value: .7 } },
    vertexShader: "varying vec2 coords; void main(){coords = uv * 2.0 - 1.0; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}",
    fragmentShader: "varying vec2 coords; uniform float strength; void main(){float v=1.0-smoothstep(.0,1.0,length(coords)); gl_FragColor=vec4(.56,.22,1.0,strength*v*v);}",
  }));
  group.add(glow);

  // Stamens spring out of the sphere and arc outward, each ending in a pointed, rice-grain anther.
  const filaments = [];
  const profile = Array.from({ length: 13 }, (_, k) => {
    const t = k / 12;
    return new Vector2(.5 * Math.pow(Math.sin(Math.PI * t), .85) * (1 - .25 * t), t - .5);
  });
  const anther = new LatheGeometry(profile, 8);
  const antherMaterial = new MeshPhongMaterial({ color: "#1f1029", emissive: "#2a1040", emissiveIntensity: .25,
    transparent: true, depthWrite: false, opacity: .96 });
  const tips = [];
  const up = new Vector3(0, 1, 0);
  for (let i = 0; i < 34; i++) {
    const theta = radians(i * 137.51 + 28);
    const elevation = radians(34 + noise(i + 42) * 44);
    const out = new Vector3(Math.sin(theta) * Math.cos(elevation), Math.sin(elevation), Math.cos(theta) * Math.cos(elevation));
    const length = .72 + noise(i + 14) * .38;
    const start = out.clone().multiplyScalar(.26);
    const flare = new Vector3(out.x * 1.35, out.y * .7, out.z * 1.35).normalize();
    const path = new CatmullRomCurve3([
      start,
      out.clone().multiplyScalar(length * .62).addScaledVector(up, .06),
      flare.multiplyScalar(length),
    ]);
    const parts = path.getPoints(10);
    parts.slice(1).forEach((point, index) => filaments.push(...parts[index], ...point));
    const tip = new Mesh(anther, antherMaterial);
    const tangent = path.getTangent(1);
    tip.position.copy(parts.at(-1)).addScaledVector(tangent, .045);
    const size = .9 + noise(i + 62) * .35;
    tip.scale.set(.042 * size, .13 * size, .042 * size);
    tip.quaternion.setFromUnitVectors(up, tangent);
    tips.push(tip);
    group.add(tip);
  }
  const wires = segments(filaments, "#0a0510", 1);
  group.add(wires);
  parent.add(group);
  return {
    group, glow, layers: [pollen, wires, ...tips], depthPoint: new Vector3(0, .18, .11),
    // keep the halo facing the camera even though the flower head is tilted
    faceCamera() {
      const inverse = new Quaternion();
      group.getWorldQuaternion(inverse).invert();
      glow.quaternion.copy(inverse.multiply(camera.quaternion));
    },
  };
}

function bloomProgress(t) {
  if (t <= 0) return 0;
  if (t >= 1) return 1;
  return 1 - Math.exp(-7.4 * t) * Math.cos(9.6 * t) * (1 - t * t);
}

export const BLOOM_SECONDS = 1.92;

export function createFlowerScene(canvas) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  renderer.setClearColor(0xffffff, 0);

  const scene = new Scene();
  const camera = new OrthographicCamera(-3, 3, 3, -3, .05, 45);
  camera.position.set(.87, 2.6, 6.9);
  camera.lookAt(-.21, .62, 0);
  camera.updateMatrixWorld();
  const light = new DirectionalLight("#ffffff", 2.05);
  light.position.set(-3, 4.5, 3);
  scene.add(new AmbientLight("#e2d6f6", 1.23), light);
  stem(scene);

  // The head nods up and to the left, off the top of the curving stem.
  const head = new Group();
  head.rotation.set(radians(20), radians(8), radians(22));
  head.position.set(.22, -.05, 0);
  scene.add(head);
  const petals = rings.flatMap((ring, index) => ring.map((dimensions, seed) => petal(dimensions, index, seed + index * 12 + 2)));
  petals.forEach(part => head.add(part.facing));
  const core = flowerCenter(head, camera);
  const depthVector = new Vector3();
  const offsetMatrix = camera.matrixWorldInverse;
  function draw(elapsed = BLOOM_SECONDS) {
    petals.forEach(part => {
      const open = bloomProgress((elapsed - part.delay) / 1.50);
      part.hinge.rotation.x = (1 - open) * part.pitch;
      part.hinge.rotation.y = (1 - open) * part.twist;
      part.hinge.rotation.z = (1 - open) * part.twist * .57;
      part.hinge.scale.set(mix(.48, 1, open), mix(.71, 1, open), mix(.72, 1, open));
    });
    const heart = bloomProgress((elapsed - .18) / 1.44);
    core.group.scale.setScalar(mix(.54, 1, heart));
    scene.updateMatrixWorld(true);
    core.faceCamera();
    core.glow.updateMatrixWorld(true);
    const ordering = [
      ...petals.map(part => ({ layers: part.layers,
        depth: depthVector.copy(part.depthPoint).applyMatrix4(part.hinge.matrixWorld).applyMatrix4(offsetMatrix).z })),
      { layers: core.layers, depth: depthVector.copy(core.depthPoint).applyMatrix4(core.group.matrixWorld).applyMatrix4(offsetMatrix).z },
    ].sort((first, second) => first.depth - second.depth);
    ordering.forEach((part, index) => part.layers.forEach((layer, j) => {
      layer.renderOrder = (index + 1) * 100 + j;
    }));
    core.glow.renderOrder = 1e6; // the halo washes over the petals around the heart, as light would
    renderer.render(scene, camera);
  }

  return {
    draw,
    resize(width, height, density = Math.min(window.devicePixelRatio || 1, 2)) {
      const aspect = width / height;
      const vertical = Math.max(2.68, 2.91 / aspect);
      camera.left = -vertical * aspect;
      camera.right = vertical * aspect;
      camera.top = vertical;
      camera.bottom = -vertical;
      camera.updateProjectionMatrix();
      renderer.setPixelRatio(density);
      renderer.setSize(width, height, false);
      // At small sizes the mesh lines crowd together and the petals turn grey: fade the inner mesh with size.
      const fade = Math.min(1, Math.max(.42, (Math.min(width, height) * density - 260) / 840));
      scene.traverse(item => {
        if (!item.isLineSegments) return;
        const base = item.material.userData.baseOpacity;
        item.material.opacity = base * (1 - item.material.userData.fade * (1 - fade));
      });
    },
    dispose() {
      const geometries = new Set(), materials = new Set();
      scene.traverse(item => {
        if (item.geometry) geometries.add(item.geometry);
        if (item.material) materials.add(item.material);
      });
      geometries.forEach(geometry => geometry.dispose());
      materials.forEach(material => material.dispose());
      renderer.dispose();
      renderer.forceContextLoss();
    },
  };
}
