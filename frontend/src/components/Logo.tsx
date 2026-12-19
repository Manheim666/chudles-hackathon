// Emblem (atom + book) box inside public/bdu-logo.webp, a 1254 px square, in source pixels.
const SRC = 1254, X0 = 280, Y0 = 170, W = 695, H = 365;

/**
 * The BDU emblem cropped from the official logo, shown light on the navy sidebar.
 * The file is navy on opaque white, so it is inverted and screen-blended: the white background drops out.
 */
export function LogoMark({ size = 34 }: { size?: number }) {
  const k = size / W;
  return (
    <span aria-hidden="true" style={{
      width: W * k, height: H * k, flex: "none",
      backgroundImage: "url(/bdu-logo.webp)", backgroundRepeat: "no-repeat",
      backgroundSize: `${SRC * k}px`, backgroundPosition: `${-X0 * k}px ${-Y0 * k}px`,
      filter: "grayscale(1) invert(1) contrast(1.8) brightness(1.15)", mixBlendMode: "screen",
    }} />
  );
}
