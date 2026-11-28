import Keycloak from "/vendor/keycloak.js";

const keycloak = new Keycloak({
  url: "http://localhost:8080",
  realm: "secure-access",
  clientId: "secure-access-frontend",
});

const elements = {
  loading: document.querySelector("#loading-view"),
  public: document.querySelector("#public-view"),
  authenticated: document.querySelector("#authenticated-view"),
  login: document.querySelector("#login-button"),
  logout: document.querySelector("#logout-button"),
  username: document.querySelector("#username"),
  role: document.querySelector("#role"),
  uploadToggle: document.querySelector("#upload-toggle"),
  uploadForm: document.querySelector("#upload-form"),
  file: document.querySelector("#document-file"),
  view: document.querySelector("#view-button"),
  documentsPanel: document.querySelector("#documents-panel"),
  documentsList: document.querySelector("#documents-list"),
  message: document.querySelector("#message"),
};

function setMessage(text = "", type = "") {
  elements.message.textContent = text;
  elements.message.className = `message ${type}`.trim();
}

function applicationRole() {
  const roles = new Set(keycloak.realmAccess?.roles ?? []);
  return ["Admin", "Editor", "Viewer"].find((role) => roles.has(role)) ?? "No application role";
}

async function apiFetch(path, options = {}) {
  try {
    await keycloak.updateToken(30);
  } catch {
    await keycloak.login();
    throw new Error("Your session expired. Redirecting to login.");
  }
  const headers = new Headers(options.headers ?? {});
  headers.set("Authorization", `Bearer ${keycloak.token}`);
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try { detail = (await response.json()).detail ?? detail; } catch { /* non-JSON response */ }
    throw new Error(detail);
  }
  return response;
}

async function loadDocuments() {
  setMessage("Loading documents…");
  try {
    const response = await apiFetch("/api/documents");
    const documents = await response.json();
    elements.documentsList.replaceChildren();
    if (!documents.length) {
      elements.documentsList.textContent = "No documents have been uploaded yet.";
    }
    for (const document of documents) {
      const row = window.document.createElement("div");
      row.className = "document";
      const description = window.document.createElement("div");
      const name = window.document.createElement("span");
      const date = window.document.createElement("time");
      const link = window.document.createElement("a");
      name.className = "document-name";
      name.textContent = document.filename;
      date.className = "document-date";
      date.dateTime = document.created_at;
      date.textContent = new Date(document.created_at).toLocaleString();
      link.href = "#";
      link.textContent = "Download";
      link.addEventListener("click", async (event) => {
        event.preventDefault();
        try {
          const fileResponse = await apiFetch(`/api/documents/${document.id}`);
          const blobUrl = URL.createObjectURL(await fileResponse.blob());
          const anchor = window.document.createElement("a");
          anchor.href = blobUrl;
          anchor.download = document.filename;
          anchor.click();
          URL.revokeObjectURL(blobUrl);
        } catch (error) { setMessage(error.message, "error"); }
      });
      description.append(name, date);
      row.append(description, link);
      elements.documentsList.append(row);
    }
    elements.documentsPanel.hidden = false;
    setMessage("");
  } catch (error) {
    setMessage(error.message, "error");
  }
}

elements.login.addEventListener("click", () => keycloak.login());
elements.logout.addEventListener("click", () => keycloak.logout({ redirectUri: window.location.origin }));
elements.view.addEventListener("click", loadDocuments);
elements.uploadToggle.addEventListener("click", () => {
  elements.uploadForm.hidden = !elements.uploadForm.hidden;
  if (!elements.uploadForm.hidden) elements.file.focus();
});
elements.uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData();
  formData.append("file", elements.file.files[0]);
  setMessage("Uploading…");
  try {
    await apiFetch("/api/documents", { method: "POST", body: formData });
    elements.uploadForm.reset();
    elements.uploadForm.hidden = true;
    setMessage("Document uploaded successfully.", "success");
    if (!elements.documentsPanel.hidden) await loadDocuments();
  } catch (error) {
    setMessage(error.message, "error");
  }
});

try {
  const authenticated = await keycloak.init({
    onLoad: "check-sso",
    flow: "standard",
    pkceMethod: "S256",
    checkLoginIframe: false,
  });
  elements.loading.hidden = true;
  if (!authenticated) {
    elements.public.hidden = false;
  } else {
    elements.authenticated.hidden = false;
    elements.username.textContent = keycloak.tokenParsed?.preferred_username ?? "user";
    const role = applicationRole();
    elements.role.textContent = role;
    const mayUpload = role === "Editor" || role === "Admin";
    elements.uploadToggle.disabled = !mayUpload;
    if (!mayUpload) elements.uploadToggle.title = "Viewer accounts cannot upload documents";
  }
} catch (error) {
  elements.loading.hidden = true;
  elements.public.hidden = false;
  setMessage(`Authentication service unavailable: ${error.message}`, "error");
}
