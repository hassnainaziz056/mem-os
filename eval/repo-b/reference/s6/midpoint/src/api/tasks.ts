import type { ApiClient } from "./client";

export interface Task {
  id: number;
  title: string;
  completed: boolean;
}

export async function listTasks(api: ApiClient): Promise<Task[]> {
  const tasks = await api.request<Array<{ id: number; title: string; done: boolean }>>("GET", "/v2/tasks");
  return tasks.map(({ id, title, done }) => ({ id, title, completed: done }));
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
