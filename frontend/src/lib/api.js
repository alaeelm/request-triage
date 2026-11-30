async function request(method, url, body) {
  const opts = { method, headers: {} };
  if (body instanceof FormData) opts.body = body;
  else if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
      : typeof data.detail === "object" && data.detail !== null ? JSON.stringify(data.detail) : data.detail;
    const err = new Error(detail || `${res.status} ${res.statusText}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  config: () => request("GET", "/api/config"),
  runs: () => request("GET", "/api/runs"),
  runBatch: (batch_path) => request("POST", "/api/runs", { batch_path }),
  uploadBatch: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("POST", "/api/runs", fd);
  },
  run: (id) => request("GET", `/api/runs/${id}`),
  report: (id) => request("GET", `/api/runs/${id}/report`),
  record: (id) => request("GET", `/api/records/${id}`),
  review: (id, payload) => request("POST", `/api/records/${id}/review`, payload),
  reopen: (id, payload) => request("POST", `/api/records/${id}/reopen`, payload),
};
