import {
  AmbientLight, BufferGeometry, CatmullRomCurve3, Color, DirectionalLight, DoubleSide,
  Float32BufferAttribute, Group, LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial, MeshPhongMaterial,
  OrthographicCamera, PlaneGeometry, Scene, ShaderMaterial, SphereGeometry, TubeGeometry, Vector3, WebGLRenderer,
} from "three";

const radians = degrees => degrees * Math.PI / 180;
const mix = (a, b, t) => a + (b - a) * t;
const smoothGrid = t => (1 - Math.cos(t * Math.PI)) / 2;

// Local petal dimensions in [azimuth, radial reach, lift, half width, bend, tip curl, cup] order.
const rings = [
  [[-21, 2.69, -.36, .89, -.30, .25, .23], [43, 2.83, .25, .98, .22, .31, .25],
   [90, 2.66, 1.50, .89, .13, -.28, .31], [137, 2.21, 2.27, .81, -.07, -.16, .33],
   [174, 2.18, 2.68, .69, -.20, -.33, .22], [-147, 2.33, 2.31, .82, -.12, -.22, .28],
   [-111, 2.51, 1.81, .83, .26, -.30, .35], [-80, 2.64, .79, .91, -.23, .11, .32],
   [-57, 2.87, .15, .98, .12, .21, .23]],
  [[-43, 1.92, .39, .68, -.29, .31, .31], [21, 1.81, .55, .76, .16, .19, .32],
   [67, 1.88, 1.44, .63, -.09, -.19, .32], [114, 1.63, 2.16, .65, -.20, -.23, .31],
   [162, 1.66, 2.38, .57, .15, -.25, .38], [-151, 1.79, 2.05, .64, .20, -.18, .27],
   [-102, 1.80, 1.62, .68, -.26, -.14, .33]],
  [[-63, 1.29, .84, .51, -.13, .24, .26], [30, 1.15, .89, .51, .22, .19, .31],
   [87, 1.24, 1.48, .46, -.04, -.17, .33], [150, 1.29, 1.87, .46, -.23, -.23, .28],
   [-122, 1.15, 1.59, .42, .15, -.20, .29]],
];

function noise(index) {
  const value = Math.sin(index * 127.1 + 19.3) * 43758.5453;
  return value - Math.floor(value);
}

function petalPoint(t, u, dimensions, seed) {
  const [, reach, lift, width, drift, curl, cup] = dimensions;
  const belly = Math.max(0, Math.sin(Math.PI * t));
  const turn = Math.max(0, (t - .73) / .27);
  const contour = Math.pow(belly, .64) * (.73 + .45 * t);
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
  const height = 35 - ring * 3;
  const width = 26 - ring * 4;
  const points = [], colours = [], triangles = [], ribs = [], crossMesh = [], border = [];
  const ink = new Color("#634194");
  const light = new Color(Math.cos(radians(dimensions[0])) < -.15 ? "#e8def4" : "#f5eff7");
  for (let row = 0; row <= height; row++) {
    for (let column = 0; column <= width; column++) {
      const y = row / height, x = column / width;
      const jitter = noise(seed * 121 + row * 41 + column);
      const t = smoothGrid(y) + (column && column < width ? (jitter - .5) * .015 * Math.sin(y * Math.PI) : 0);
      const u = smoothGrid(x) * 2 - 1 + (jitter - .5) * .043 * Math.sin(x * Math.PI) * Math.sin(y * Math.PI);
      points.push(petalPoint(t, u, dimensions, seed));
      const tint = light.clone().lerp(ink, (1 - t) ** 3.1 * (.29 + ring * .052));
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

function segments(points, color, opacity) {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(points, 3));
  return new LineSegments(geometry, new LineBasicMaterial({ color, opacity, transparent: true, depthWrite: false }));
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
  const wire = segments(ribs, "#1d1526", (.51 + ring * .035) * (.91 + noise(seed) * .14));
  const cross = segments(crossMesh, "#282032", .27 + ring * .04);
  const outline = segments(border, "#201626", .8);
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
  const geometry = new TubeGeometry(curve, lengthSegments, .077, radialSegments, false);
  const surface = new Mesh(geometry, new MeshBasicMaterial({ color: "#e0d8e2" }));
  const points = geometry.getAttribute("position");
  const fibers = [];
  const near = new Vector3(), far = new Vector3();
  for (let r = 0; r < lengthSegments; r++) {
    for (let c = 0; c < radialSegments; c++) {
      const i = r * stride + c;
      fibers.push(...near.fromBufferAttribute(points, i), ...far.fromBufferAttribute(points, i + stride));
    }
  }
  const wire = segments(fibers, "#251a2a", .76);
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

function flowerCenter(scene, camera) {
  const group = new Group();
  group.position.set(.02, .25, -.06);
  const pollen = new Mesh(
    new SphereGeometry(.394, 36, 25),
    new MeshPhongMaterial({ color: "#7b25ed", emissive: "#5816be", emissiveIntensity: .44,
      shininess: 38, specular: "#9060c8", depthWrite: false, transparent: true, opacity: .95 }),
  );
  pollen.scale.set(1, 1.03, .89);
  group.add(pollen);
  const glow = new Mesh(new PlaneGeometry(1.8, 1.8), new ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { strength: { value: .49 } },
    vertexShader: "varying vec2 coords; void main(){coords = uv * 2.0 - 1.0; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}",
    fragmentShader: "varying vec2 coords; uniform float strength; void main(){float v=1.0-smoothstep(.06,1.0,length(coords)); gl_FragColor=vec4(.53,.08,.99,strength*v*v);}",
  }));
  glow.quaternion.copy(camera.quaternion);
  group.add(glow);

  const filaments = [];
  const head = new SphereGeometry(1, 8, 7);
  const headMaterial = new MeshPhongMaterial({ color: "#281833", emissive: "#261138", emissiveIntensity: .18,
    transparent: true, depthWrite: false, opacity: .95 });
  const tips = [];
  for (let i = 0; i < 30; i++) {
    const theta = radians(i * 137.51 + 28);
    const x = Math.sin(theta), z = Math.cos(theta);
    const front = z > .23;
    const radius = .50 + noise(i + 14) * .43;
    const high = (front ? .32 : .46) + noise(i + 42) * (front ? .37 : .56);
    const path = new CatmullRomCurve3([
      new Vector3(x * .21, .03, z * .21),
      new Vector3(x * radius * .60, high * .44, z * radius * .53),
      new Vector3(x * radius, high, z * radius),
    ]);
    const parts = path.getPoints(10);
    parts.slice(1).forEach((point, index) => filaments.push(...parts[index], ...point));
    const tip = new Mesh(head, headMaterial);
    tip.position.copy(parts.at(-1));
    tip.scale.set(.029, .052 + noise(i + 62) * .021, .032);
    tip.quaternion.setFromUnitVectors(new Vector3(0, 1, 0), path.getTangent(1));
    tips.push(tip);
    group.add(tip);
  }
  const wires = segments(filaments, "#21142b", .89);
  group.add(wires);
  scene.add(group);
  return { group, layers: [glow, pollen, wires, ...tips], depthPoint: new Vector3(0, .43, .05) };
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
  camera.position.set(.87, 4.16, 6.6);
  camera.lookAt(-.21, .48, 0);
  camera.updateMatrixWorld();
  const light = new DirectionalLight("#ffffff", 2.05);
  light.position.set(-3, 4.5, 3);
  scene.add(new AmbientLight("#e2d6f6", 1.23), light);
  stem(scene);

  const petals = rings.flatMap((ring, index) => ring.map((dimensions, seed) => petal(dimensions, index, seed + index * 12 + 2)));
  petals.forEach(part => scene.add(part.facing));
  const core = flowerCenter(scene, camera);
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
    const ordering = [
      ...petals.map(part => ({ layers: part.layers,
        depth: depthVector.copy(part.depthPoint).applyMatrix4(part.hinge.matrixWorld).applyMatrix4(offsetMatrix).z })),
      { layers: core.layers, depth: depthVector.copy(core.depthPoint).applyMatrix4(offsetMatrix).z },
    ].sort((first, second) => first.depth - second.depth);
    ordering.forEach((part, index) => part.layers.forEach((layer, j) => {
      layer.renderOrder = (index + 1) * 100 + j;
    }));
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
