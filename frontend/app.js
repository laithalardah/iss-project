import Keycloak from "/vendor/keycloak.js";

// Keycloak handles the login redirect and the Authorization Code + PKCE flow.
// After login, the access token is available as keycloak.token.
var keycloak = new Keycloak({
  url: "http://localhost:8080",
  realm: "secure-access",
  clientId: "secure-access-frontend"
});

// Get the HTML elements once so the rest of the code is easy to read.
var loadingView = document.getElementById("loading-view");
var publicView = document.getElementById("public-view");
var authenticatedView = document.getElementById("authenticated-view");
var loginButton = document.getElementById("login-button");
var logoutButton = document.getElementById("logout-button");
var usernameText = document.getElementById("username");
var roleText = document.getElementById("role");
var uploadButton = document.getElementById("upload-toggle");
var uploadForm = document.getElementById("upload-form");
var fileInput = document.getElementById("document-file");
var viewButton = document.getElementById("view-button");
var documentsPanel = document.getElementById("documents-panel");
var documentsList = document.getElementById("documents-list");
var messageText = document.getElementById("message");


function showMessage(message, type) {
  messageText.textContent = message || "";
  messageText.className = "message";

  if (type) {
    messageText.className = "message " + type;
  }
}


function getUserRole() {
  var roles = keycloak.realmAccess.roles;

  if (roles.indexOf("Admin") !== -1) {
    return "Admin";
  }

  if (roles.indexOf("Editor") !== -1) {
    return "Editor";
  }

  if (roles.indexOf("Viewer") !== -1) {
    return "Viewer";
  }

  return "No application role";
}


async function callApi(url, options) {
  if (!options) {
    options = {};
  }

  // Refresh the token if it will expire in the next 30 seconds.
  await keycloak.updateToken(30);

  if (!options.headers) {
    options.headers = {};
  }

  // This is how the browser sends the Keycloak token to FastAPI.
  options.headers.Authorization = "Bearer " + keycloak.token;

  var response = await fetch(url, options);

  if (!response.ok) {
    var errorData = await response.json();
    throw new Error(errorData.detail || "Request failed");
  }

  return response;
}


function createDocumentRow(documentData) {
  var row = document.createElement("div");
  row.className = "document";

  var description = document.createElement("div");

  var name = document.createElement("span");
  name.className = "document-name";
  name.textContent = documentData.filename;

  var date = document.createElement("time");
  date.className = "document-date";
  date.textContent = new Date(documentData.created_at).toLocaleString();

  var downloadLink = document.createElement("a");
  downloadLink.href = "#";
  downloadLink.textContent = "Download";
  downloadLink.onclick = function (event) {
    event.preventDefault();
    downloadDocument(documentData.id, documentData.filename);
  };

  description.appendChild(name);
  description.appendChild(date);
  row.appendChild(description);
  row.appendChild(downloadLink);

  return row;
}


async function loadDocuments() {
  showMessage("Loading documents...");

  try {
    var response = await callApi("/api/documents");
    var documents = await response.json();

    documentsList.innerHTML = "";

    if (documents.length === 0) {
      documentsList.textContent = "No documents have been uploaded yet.";
    }

    for (var i = 0; i < documents.length; i++) {
      var row = createDocumentRow(documents[i]);
      documentsList.appendChild(row);
    }

    documentsPanel.hidden = false;
    showMessage("");
  } catch (error) {
    showMessage(error.message, "error");
  }
}


async function downloadDocument(documentId, filename) {
  try {
    var response = await callApi("/api/documents/" + documentId);
    var fileBlob = await response.blob();
    var temporaryUrl = URL.createObjectURL(fileBlob);

    var temporaryLink = document.createElement("a");
    temporaryLink.href = temporaryUrl;
    temporaryLink.download = filename;
    temporaryLink.click();

    URL.revokeObjectURL(temporaryUrl);
  } catch (error) {
    showMessage(error.message, "error");
  }
}


async function uploadDocument(event) {
  event.preventDefault();

  var formData = new FormData();
  formData.append("file", fileInput.files[0]);

  showMessage("Uploading...");

  try {
    await callApi("/api/documents", {
      method: "POST",
      body: formData
    });

    uploadForm.reset();
    uploadForm.hidden = true;
    showMessage("Document uploaded successfully.", "success");
  } catch (error) {
    showMessage(error.message, "error");
  }
}


function showAuthenticatedPage() {
  loadingView.hidden = true;
  authenticatedView.hidden = false;

  usernameText.textContent = keycloak.tokenParsed.preferred_username;

  var role = getUserRole();
  roleText.textContent = role;

  if (role === "Viewer" || role === "No application role") {
    uploadButton.disabled = true;
    uploadButton.title = "Your role cannot upload documents";
  }
}


function showPublicPage() {
  loadingView.hidden = true;
  publicView.hidden = false;
}


function login() {
  keycloak.login();
}


function logout() {
  keycloak.logout({ redirectUri: window.location.origin });
}


function toggleUploadForm() {
  uploadForm.hidden = !uploadForm.hidden;
}


loginButton.onclick = login;
logoutButton.onclick = logout;
viewButton.onclick = loadDocuments;
uploadButton.onclick = toggleUploadForm;
uploadForm.onsubmit = uploadDocument;


// Start the authentication check when the page loads.
keycloak.init({
  onLoad: "check-sso",
  flow: "standard",
  pkceMethod: "S256",
  checkLoginIframe: false
}).then(function (isLoggedIn) {
  if (isLoggedIn) {
    showAuthenticatedPage();
  } else {
    showPublicPage();
  }
}).catch(function () {
  showPublicPage();
  showMessage("Could not connect to Keycloak.", "error");
});
