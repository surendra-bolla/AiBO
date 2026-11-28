import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata={title:"AiBO",description:"Controlled AI operations for SMEs"};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>}
