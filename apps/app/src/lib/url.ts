/**
 * Return search params with the inspector's `query` selection applied. Keeps
 * unrelated params intact, and always removes `token` so syncing the URL can
 * never put the local session credential back into the address bar.
 */
export function searchParamsWithQuery(current: URLSearchParams, queryId: string | null): URLSearchParams {
  const next = new URLSearchParams(current);
  next.delete("token");
  if (queryId) next.set("query", queryId);
  else next.delete("query");
  return next;
}
