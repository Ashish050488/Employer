// FILE: src/hooks/shared/useMagnetic.ts
// A control that leans toward the cursor as it approaches, and springs back
// when the cursor leaves.
//
// Why this and not a hover scale: a hover state is binary — the control knows
// only that a pointer is somewhere on top of it. Magnetism is continuous, so
// the control appears to notice you before you arrive. That single difference
// is most of what separates a page that feels authored from one that feels
// assembled, and it costs one rAF-throttled listener.
//
// Guards, all deliberate:
//   • fine pointers only — on a touchscreen there is no cursor to lean toward,
//     and the listener would fire on every tap
//   • prefers-reduced-motion disables it outright
//   • writes are batched into one rAF, so a fast sweep across the viewport
//     cannot queue more work than the compositor can retire
//   • transform only, so nothing here triggers layout
import { useEffect, useRef } from 'react';

export function useMagnetic<T extends HTMLElement>(
  /** How far outside the control the pull begins, in px. */
  radius = 56,
  /** Share of the cursor's offset the control travels. Above ~0.4 it stops
      reading as a control and starts reading as a toy. */
  pull = 0.28,
) {
  const ref = useRef<T | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    let frame = 0;
    let tx = 0;
    let ty = 0;

    const apply = () => {
      frame = 0;
      el.style.transform = tx || ty ? `translate3d(${tx}px, ${ty}px, 0)` : '';
    };

    const onMove = (event: PointerEvent) => {
      const box = el.getBoundingClientRect();
      const cx = box.left + box.width / 2;
      const cy = box.top + box.height / 2;
      const dx = event.clientX - cx;
      const dy = event.clientY - cy;

      // Measured from the control's edge, not its centre, so a wide pill and a
      // small icon button both begin to pull at the same distance from the
      // cursor rather than the wide one grabbing from much further away.
      const reach = Math.hypot(
        Math.max(0, Math.abs(dx) - box.width / 2),
        Math.max(0, Math.abs(dy) - box.height / 2),
      );

      if (reach > radius) {
        if (tx === 0 && ty === 0) return;
        tx = 0;
        ty = 0;
      } else {
        // Falls off toward the edge of the radius, so the control eases into
        // the pull instead of snapping the moment the cursor crosses in.
        const strength = (1 - reach / radius) * pull;
        tx = dx * strength;
        ty = dy * strength;
      }
      if (!frame) frame = requestAnimationFrame(apply);
    };

    const onLeave = () => {
      tx = 0;
      ty = 0;
      if (!frame) frame = requestAnimationFrame(apply);
    };

    window.addEventListener('pointermove', onMove, { passive: true });
    el.addEventListener('pointerleave', onLeave);
    return () => {
      window.removeEventListener('pointermove', onMove);
      el.removeEventListener('pointerleave', onLeave);
      if (frame) cancelAnimationFrame(frame);
      el.style.transform = '';
    };
  }, [radius, pull]);

  return ref;
}
