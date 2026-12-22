import axios from "axios";

export interface DocumentInfo {
  doc_id: string;
  filename: string;
  file_type: string;
  uploaded_at: string;
  characters: number;
  chunks: number;
}

export interface Source {
  doc_id: string;
  filename: string;
  text: string;
  score: number;
}

export interface Answer {
  answer: string;
  session_id: string;
  sources: Source[];
  workflow_log: string[];
  edited: boolean;
}

export interface Question {
  question: string;
  doc_ids: string[];
  session_id: string | null;
  use_agents: boolean;
}

const http = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
});

export const listDocuments = async () => (await http.get<DocumentInfo[]>("/documents")).data;

export const uploadDocument = async (file: File) => {
  const form = new FormData();
  form.append("file", file);
  return (await http.post<DocumentInfo>("/documents", form)).data;
};

export const deleteDocument = async (docId: string) => {
  await http.delete(`/documents/${encodeURIComponent(docId)}`);
};

export const ask = async (question: Question) => (await http.post<Answer>("/ask", question)).data;

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (!error.response) return "Cannot reach the backend. Check that it is running.";
  }
  return "Something went wrong. Try again.";
}
