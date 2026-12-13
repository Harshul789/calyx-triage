import React, { useEffect, useRef, useState } from "react";

function HeroFlower({ animate, className }) {
  const host = useRef(null);
  const canvas = useRef(null);
  const [renderer, setRenderer] = useState("loading");
  const [bloom, setBloom] = useState("opening");

  useEffect(() => {
    const element = host.current;
    const surface = canvas.current;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let mounted = true;
    let frame = 0;
    let scene;
    let observer;
    let elapsed = 0;
    function usePoster() {
      window.cancelAnimationFrame(frame);
      if (mounted) {
        setRenderer("poster");
        setBloom("open");
      }
    }

    function handleContextLoss(event) {
      event.preventDefault();
      usePoster();
      observer?.disconnect();
      window.removeEventListener("resize", resize);
    }

    function resize() {
      const { clientWidth: width, clientHeight: height } = element;
      if (!width || !height || !scene) return;
      scene.resize(width, height);
      scene.draw(elapsed);
    }

    surface.addEventListener("webglcontextlost", handleContextLoss);
    import("./flowerScene.js").then(({ createFlowerScene, BLOOM_SECONDS }) => {
      if (!mounted) return;
      try {
        scene = createFlowerScene(surface);
        elapsed = !animate || motion.matches ? BLOOM_SECONDS : 0;
        resize();
        observer = new ResizeObserver(resize);
        observer.observe(element);
        window.addEventListener("resize", resize);
        setRenderer("webgl");
        if (elapsed === BLOOM_SECONDS) {
          setBloom("open");
          return;
        }
        let start;
        function draw(timestamp) {
          start ??= timestamp;
          elapsed = motion.matches ? BLOOM_SECONDS : Math.min(BLOOM_SECONDS, (timestamp - start) / 1000);
          scene.draw(elapsed);
          if (elapsed < BLOOM_SECONDS) frame = window.requestAnimationFrame(draw);
          else setBloom("open");
        }
        frame = window.requestAnimationFrame(draw);
      } catch {
        usePoster();
      }
    }, usePoster);

    return () => {
      mounted = false;
      window.cancelAnimationFrame(frame);
      observer?.disconnect();
      window.removeEventListener("resize", resize);
      surface.removeEventListener("webglcontextlost", handleContextLoss);
      scene?.dispose();
    };
  }, [animate]);

  return <div ref={host} className={"hero-flower " + className} role="img"
    aria-label="A three-quarter-view wireframe flower with a violet core"
    data-flower-renderer={renderer} data-flower-bloom={bloom}>
    <canvas ref={canvas} aria-hidden="true" />
    {renderer === "poster" && <img src="/bloom-still.webp" alt="" />}
  </div>;
}

export function Flower({ animate = false, small = false, stage = 4, className = "" }) {
  if (!small) return <HeroFlower animate={animate} className={className} />;
  return <svg className={"small-flower " + className} viewBox="0 0 42 42" aria-hidden="true">
    {[[-70, 0], [-38, 1], [0, 2], [38, 1], [70, 0]].map(([angle, lift]) =>
      <path key={angle} d="M21 28C11 20 14 10 21 6c7 5 10 14 0 22Z"
        transform={'rotate(' + angle * (0.3 + stage * 0.175) + ' 21 28)'}
        fill={lift === 2 ? "#f0e8ff" : "none"} stroke="#7643bd" strokeWidth="1" />)}
    <circle cx="21" cy="28" r="3.1" fill="#7a36df" />
    <path d="M21 30c1 4 2 5 2 8" fill="none" stroke="#7643bd" strokeWidth="1" />
  </svg>;
}
