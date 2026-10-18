export interface Route {
  path: string;
  query: URLSearchParams;
}

/** The current hash route, e.g. "#/login?next=%2Ftasks" -> { path: "/login", query: next=/tasks }. */
export function currentRoute(): Route {
  const hash = location.hash.replace(/^#/, "");
  const [path, query = ""] = hash.split("?");
  return { path: path || "/tasks", query: new URLSearchParams(query) };
}

export function navigate(path: string): void {
  location.hash = path;
}

export function onRouteChange(listener: () => void): () => void {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}
