import { supabase } from "./supabase";

export async function apiFetch(path, options = {}) {
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

  if (!apiBaseUrl) {
    throw new Error("Missing VITE_API_BASE_URL.");
  }

  const { data, error } = await supabase.auth.getSession();

  if (error) {
    throw error;
  }

  const headers = new Headers(options.headers);

  if (data.session?.access_token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${data.session.access_token}`);
  }

  if (
    typeof FormData !== "undefined" &&
    options.body instanceof FormData
  ) {
    headers.delete("Content-Type");
  }

  const baseUrl = apiBaseUrl.replace(/\/+$/, "");
  const endpoint = `${baseUrl}/${String(path).replace(/^\/+/, "")}`;

  return fetch(endpoint, {
    ...options,
    headers,
  });
}
