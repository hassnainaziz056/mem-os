import type { ApiClient } from "./client";

export interface Task {
  id: number;
  title: string;
  completed: boolean;
}

export function listTasks(api: ApiClient): Promise<Task[]> {
  return api.request<Task[]>("GET", "/todos");
}

export function createTask(api: ApiClient, title: string): Promise<Task> {
  return api.request<Task>("POST", "/todos", { title });
}

export function setCompleted(api: ApiClient, id: number, completed: boolean): Promise<Task> {
  return api.request<Task>("PATCH", `/todos/${id}`, { completed });
}

export function deleteTask(api: ApiClient, id: number): Promise<void> {
  return api.request<void>("DELETE", `/todos/${id}`);
}
