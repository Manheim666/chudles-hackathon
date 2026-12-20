export function LogoMark({ size = 34, tone = "light" }: { size?: number; tone?: "light" | "natural" }) {
  return (
    <span aria-hidden="true" className="logo-mark" data-tone={tone} style={{
      width: size, height: size, flex: "none",
      backgroundImage: "url(/bdu-logo.webp)", backgroundRepeat: "no-repeat", backgroundSize: "contain",
    }} />
  );
}
