import { api } from './api';
import type {
  Activity,
  AuthTokenResponse,
  Comment,
  DashboardOverview,
  HealthResponse,
  PaginatedResponse,
  Project,
  ProjectMember,
  ProjectStatus,
  Task,
  TaskFilters,
  TaskPriority,
  TaskStatus,
  User,
  UserSummary,
  Workspace,
  WorkspaceMember,
  WorkspaceRole,
  WorkspaceSummary,
} from '../types';

export const authApi = {
  register: (data: { full_name: string; email: string; password: string; job_title?: string }) =>
    api.post<AuthTokenResponse>('/auth/register', data).then((r) => r.data),
  login: (data: { email: string; password: string }) =>
    api.post<AuthTokenResponse>('/auth/login', data).then((r) => r.data),
  refresh: (csrf?: string | null) =>
    api
      .post<AuthTokenResponse>('/auth/refresh', {}, { headers: csrf ? { 'X-CSRF-Token': csrf } : {} })
      .then((r) => r.data),
  logout: () => api.post<{ message: string }>('/auth/logout').then((r) => r.data),
  me: () => api.get<User>('/auth/me').then((r) => r.data),
  updateProfile: (data: { full_name?: string; job_title?: string; avatar_color?: string }) =>
    api.patch<User>('/users/me', data).then((r) => r.data),
  changePassword: (data: { current_password: string; new_password: string }) =>
    api.post<{ message: string }>('/users/me/change-password', data).then((r) => r.data),
  searchUsers: (q: string) =>
    api.get<UserSummary[]>('/users/search', { params: { q, limit: 8 } }).then((r) => r.data),
  health: () => api.get<HealthResponse>('/health').then((r) => r.data),
};

export const workspacesApi = {
  list: () => api.get<Workspace[]>('/workspaces').then((r) => r.data),
  get: (id: string) => api.get<Workspace>(`/workspaces/${id}`).then((r) => r.data),
  summary: (id: string) => api.get<WorkspaceSummary>(`/workspaces/${id}/summary`).then((r) => r.data),
  create: (data: { name: string; description?: string }) =>
    api.post<Workspace>('/workspaces', data).then((r) => r.data),
  update: (id: string, data: { name?: string; description?: string }) =>
    api.patch<Workspace>(`/workspaces/${id}`, data).then((r) => r.data),
  remove: (id: string) => api.delete<{ message: string }>(`/workspaces/${id}`).then((r) => r.data),
  listMembers: (id: string) => api.get<WorkspaceMember[]>(`/members/workspaces/${id}`).then((r) => r.data),
  addMember: (id: string, data: { email: string; role: WorkspaceRole }) =>
    api.post<WorkspaceMember>(`/members/workspaces/${id}`, data).then((r) => r.data),
  updateMemberRole: (id: string, userId: string, role: WorkspaceRole) =>
    api.patch<WorkspaceMember>(`/members/workspaces/${id}/${userId}`, { role }).then((r) => r.data),
  removeMember: (id: string, userId: string) =>
    api.delete<{ message: string }>(`/members/workspaces/${id}/${userId}`).then((r) => r.data),
};

export const projectsApi = {
  list: (workspaceId: string, status?: string) =>
    api
      .get<Project[]>('/projects', {
        params: { workspace_id: workspaceId, ...(status ? { status } : {}) },
      })
      .then((r) => r.data),
  get: (id: string) => api.get<Project>(`/projects/${id}`).then((r) => r.data),
  create: (data: {
    workspace_id: string;
    name: string;
    key?: string;
    description?: string;
    status?: ProjectStatus;
    start_date?: string | null;
    due_date?: string | null;
  }) => api.post<Project>('/projects', data).then((r) => r.data),
  update: (
    id: string,
    data: {
      name?: string;
      description?: string;
      status?: ProjectStatus;
      start_date?: string | null;
      due_date?: string | null;
    }
  ) => api.patch<Project>(`/projects/${id}`, data).then((r) => r.data),
  archive: (id: string) => api.post<Project>(`/projects/${id}/archive`).then((r) => r.data),
  remove: (id: string) => api.delete<{ message: string }>(`/projects/${id}`).then((r) => r.data),
  listMembers: (id: string) => api.get<ProjectMember[]>(`/members/projects/${id}`).then((r) => r.data),
  addMember: (id: string, userId: string) =>
    api.post<ProjectMember>(`/members/projects/${id}`, { user_id: userId }).then((r) => r.data),
  removeMember: (id: string, userId: string) =>
    api.delete<{ message: string }>(`/members/projects/${id}/${userId}`).then((r) => r.data),
};

export const tasksApi = {
  list: (filters: TaskFilters) =>
    api.get<PaginatedResponse<Task>>('/tasks', { params: filters }).then((r) => r.data),
  get: (id: string) => api.get<Task>(`/tasks/${id}`).then((r) => r.data),
  create: (data: {
    project_id: string;
    title: string;
    description?: string;
    assignee_id?: string | null;
    priority?: TaskPriority;
    status?: TaskStatus;
    labels?: string[];
    due_date?: string | null;
  }) => api.post<Task>('/tasks', data).then((r) => r.data),
  update: (
    id: string,
    data: {
      title?: string;
      description?: string;
      assignee_id?: string | null;
      clear_assignee?: boolean;
      priority?: TaskPriority;
      status?: TaskStatus;
      labels?: string[];
      due_date?: string | null;
      clear_due_date?: boolean;
    }
  ) => api.patch<Task>(`/tasks/${id}`, data).then((r) => r.data),
  move: (id: string, data: { status: TaskStatus; position: number }) =>
    api.patch<Task>(`/tasks/${id}/move`, data).then((r) => r.data),
  remove: (id: string) => api.delete<{ message: string }>(`/tasks/${id}`).then((r) => r.data),
  history: (id: string) =>
    api.get<PaginatedResponse<Activity>>(`/tasks/${id}/history`).then((r) => r.data),
};

export const commentsApi = {
  list: (taskId: string) => api.get<Comment[]>(`/comments/tasks/${taskId}`).then((r) => r.data),
  add: (taskId: string, content: string) =>
    api.post<Comment>(`/comments/tasks/${taskId}`, { content }).then((r) => r.data),
  update: (commentId: string, content: string) =>
    api.patch<Comment>(`/comments/${commentId}`, { content }).then((r) => r.data),
  remove: (commentId: string) => api.delete<{ message: string }>(`/comments/${commentId}`).then((r) => r.data),
};

export const activitiesApi = {
  list: (params: { workspace_id?: string; project_id?: string; page?: number; page_size?: number }) =>
    api.get<PaginatedResponse<Activity>>('/activities', { params }).then((r) => r.data),
};

export const dashboardApi = {
  overview: (workspaceId: string) =>
    api.get<DashboardOverview>('/dashboard/overview', { params: { workspace_id: workspaceId } }).then((r) => r.data),
};
