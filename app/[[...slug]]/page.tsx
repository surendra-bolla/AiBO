import { Workspace } from "@/components/workspace";
export default async function Page({params}:{params:Promise<{slug?:string[]}>}){const p=await params; return <Workspace view={p.slug?.[0]||"dashboard"}/>}
