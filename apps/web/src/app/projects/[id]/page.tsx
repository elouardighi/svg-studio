"use client";

import { useParams } from "next/navigation";
import { Editor } from "@/components/editor/editor";

export default function ProjectEditorPage() {
  const params = useParams<{ id: string }>();
  return <Editor key={params.id} projectId={params.id} />;
}
