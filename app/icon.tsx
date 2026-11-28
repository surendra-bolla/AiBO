import { ImageResponse } from "next/og";

export const size = { width: 64, height: 64 };
export const contentType = "image/png";

export default function Icon() {
  return new ImageResponse(
    <div style={{
      display: "flex", position: "relative", width: 64, height: 64,
      borderRadius: 15, background: "#13233a",
    }}>
      <div style={{ position: "absolute", left: 17, top: 26, width: 6, height: 22, borderRadius: 3, background: "#fff", transform: "rotate(26deg)" }} />
      <div style={{ position: "absolute", left: 29, top: 15, width: 6, height: 34, borderRadius: 3, background: "#fff", transform: "rotate(26deg)" }} />
      <div style={{ position: "absolute", left: 42, top: 15, width: 6, height: 14, borderRadius: 3, background: "#9ceacc", transform: "rotate(26deg)" }} />
    </div>,
    size,
  );
}
