// Emblem (atom + book) box inside public/bdu-logo.webp, a 1254 px square, in source pixels.
const SRC = 1254, X0 = 280, Y0 = 170, W = 695, H = 365;

/**
 * The BDU emblem cropped from the official logo.
 * tone "light" draws it white for navy backgrounds (the default, used by /send); "natural" keeps the logo's own
 * navy and blue on light surfaces and turns light only in dark mode (styles in globals.css, .logo-mark).
 */
export function LogoMark({ size = 34, tone = "light" }: { size?: number; tone?: "light" | "natural" }) {
  const k = size / W;
  return (
    <span aria-hidden="true" className="logo-mark" data-tone={tone} style={{
      width: W * k, height: H * k, flex: "none",
      backgroundImage: "url(/bdu-logo.webp)", backgroundRepeat: "no-repeat",
      backgroundSize: `${SRC * k}px`, backgroundPosition: `${-X0 * k}px ${-Y0 * k}px`,
    }} />
  );
}
