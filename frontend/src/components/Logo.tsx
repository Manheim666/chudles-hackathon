const SRC = 1254, X0 = 280, Y0 = 170, W = 695, H = 365;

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
