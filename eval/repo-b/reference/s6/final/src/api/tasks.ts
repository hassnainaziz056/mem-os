import type { ApiClient } from "./client";

export interface Task {
  id: number;
  title: string;
  done: boolean;
}

export function listTasks(api: ApiClient, filter?: { done: boolean }): Promise<Task[]> {
  return api.request<Task[]>("GET", filter ? `/v2/tasks?done=${filter.done}` : "/v2/tasks");
}

export function createTask(api: ApiClient, title: string): Promise<Task> {
  return api.request<Task>("POST", "/v2/tasks", { title });
}

export function setDone(api: ApiClient, id: number, done: boolean): Promise<Task> {
  return api.request<Task>("PATCH", `/v2/tasks/${id}`, { done });
}

export function deleteTask(api: ApiClient, id: number): Promise<void> {
  return api.request<void>("DELETE", `/v2/tasks/${id}`);
}
