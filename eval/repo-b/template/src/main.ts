import { createApiClient } from "./api/client";
import { createApp } from "./app";
import { apiBaseUrl } from "./config";

createApp(document.getElementById("app")!, { api: createApiClient(apiBaseUrl()) });
