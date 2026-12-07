import { useEffect, useState } from "react";

type Props = {
  src: string;
  alt: string;
  /** Clockwise preview rotation in degrees (0, 90, 180, 270). The box adapts: a 90/270 turn swaps the proportions. */
  rotateCw?: number;
  /** Cap on the rendered height in px (default 600, from the stylesheet). */
  maxHeight?: number;
  className?: string;
  onError?: () => void;
};

/**
 * One preview for every driving-licence image (onboarding, People, compliance, replacement, document history).
 * Uses the image's natural proportions with object-fit: contain, so a landscape card (1000x631) and a portrait card
 * (631x1000) both show whole. A manual Rotate re-draws the pixels, so the layout box follows the rotated shape
 * instead of a CSS transform leaving the old landscape box behind.
 */
export default function DlPreviewImage({ src, alt, rotateCw = 0, maxHeight, className, onError }: Props) {
  const turn = (((Math.round(rotateCw / 90) * 90) % 360) + 360) % 360;
  const [shown, setShown] = useState<string>(src);

  useEffect(() => {
    if (turn === 0) {
      setShown(src);
      return;
    }
    let cancelled = false;
    let made: string | null = null;
    const img = new Image();
    img.onload = () => {
      if (cancelled) return;
      const swap = turn === 90 || turn === 270;
      const canvas = document.createElement("canvas");
      canvas.width = swap ? img.naturalHeight : img.naturalWidth;
      canvas.height = swap ? img.naturalWidth : img.naturalHeight;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.translate(canvas.width / 2, canvas.height / 2);
      ctx.rotate((turn * Math.PI) / 180);
      ctx.drawImage(img, -img.naturalWidth / 2, -img.naturalHeight / 2);
      canvas.toBlob((blob) => {
        if (!blob || cancelled) return;
        made = URL.createObjectURL(blob);
        setShown(made);
      }, "image/jpeg", 0.92);
    };
    img.onerror = () => {
      if (!cancelled) setShown(src);
    };
    img.src = src;
    return () => {
      cancelled = true;
      if (made) URL.revokeObjectURL(made);
    };
  }, [src, turn]);

  return (
    <div className={`dl-preview ${className ?? ""}`.trim()}>
      <img src={shown} alt={alt} style={maxHeight ? { maxHeight } : undefined} onError={onError} />
    </div>
  );
}
