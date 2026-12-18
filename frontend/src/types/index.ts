export type WorkspaceRole = 'owner' | 'admin' | 'member';
export type ProjectStatus = 'planning' | 'active' | 'on_hold' | 'completed' | 'archived';
export type TaskStatus = 'backlog' | 'todo' | 'in_progress' | 'in_review' | 'done';
export type TaskPriority = 'low' | 'medium' | 'high' | 'critical';

export interface UserSummary {
  id: string;
  full_name: string;
  email: string;
  avatar_color: string;
  job_title?: string | null;
}

export interface User extends UserSummary {
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  csrf_token: string;
  user: User;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string;
  owner_id: string;
  current_user_role: WorkspaceRole;
  member_count: number;
  project_count: number;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceSummary {
  workspace_id: string;
  name: string;
  member_count: number;
  project_count: number;
  active_project_count: number;
  task_count: number;
  completed_task_count: number;
  overdue_task_count: number;
  completion_rate: number;
}

export interface WorkspaceMember {
  id: string;
  workspace_id: string;
  user: UserSummary;
  role: WorkspaceRole;
  joined_at: string;
}

export interface Project {
  id: string;
  workspace_id: string;
  name: string;
  key: string;
  description: string;
  status: ProjectStatus;
  start_date?: string | null;
  due_date?: string | null;
  owner_id: string;
  task_count: number;
  completed_task_count: number;
  progress_percent: number;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectMember {
  id: string;
  project_id: string;
  user: UserSummary;
  added_at: string;
}

export interface Task {
  id: string;
  identifier: string;
  workspace_id: string;
  project_id: string;
  project_name?: string | null;
  project_key?: string | null;
  title: string;
  description: string;
  assignee?: UserSummary | null;
  reporter?: UserSummary | null;
  priority: TaskPriority;
  status: TaskStatus;
  labels: string[];
  due_date?: string | null;
  is_overdue: boolean;
  position: number;
  comment_count: number;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Comment {
  id: string;
  task_id: string;
  author: UserSummary;
  content: string;
  is_edited: boolean;
  created_at: string;
  updated_at: string;
}

export interface Activity {
  id: string;
  workspace_id: string;
  project_id?: string | null;
  task_id?: string | null;
  task_identifier?: string | null;
  actor?: UserSummary | null;
  action: string;
  message: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ChartSlice {
  name: string;
  key: string;
  value: number;
}

export interface ProjectProgressItem {
  id: string;
  name: string;
  key: string;
  status: ProjectStatus;
  total_tasks: number;
  completed_tasks: number;
  progress_percent: number;
}

export interface CompletionTrendPoint {
  date: string;
  created: number;
  completed: number;
}

export interface DashboardOverview {
  workspace_id: string;
  total_projects: number;
  total_tasks: number;
  completed_tasks: number;
  pending_tasks: number;
  in_progress_tasks: number;
  overdue_tasks: number;
  assigned_to_me: number;
  status_distribution: ChartSlice[];
  priority_distribution: ChartSlice[];
  project_progress: ProjectProgressItem[];
  completion_trend: CompletionTrendPoint[];
  upcoming_deadlines: Task[];
  recent_activity: Activity[];
  cache_hit: boolean;
}

export interface HealthResponse {
  status: string;
  mongodb: string;
  redis: string;
  version: string;
}

export interface TaskFilters {
  workspace_id?: string;
  project_id?: string;
  search?: string;
  status?: string;
  priority?: string;
  assignee_id?: string;
  label?: string;
  overdue?: boolean;
  sort_by?: 'created_at' | 'updated_at' | 'due_date' | 'priority' | 'position';
  sort_dir?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
}
