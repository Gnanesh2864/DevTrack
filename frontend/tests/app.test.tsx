import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ToastProvider } from '../src/context/ToastContext';
import { AuthProvider } from '../src/context/AuthContext';
import { WorkspaceProvider } from '../src/context/WorkspaceContext';
import { ProtectedRoute } from '../src/routes/ProtectedRoute';
import { LoginPage } from '../src/pages/LoginPage';
import { RegisterPage } from '../src/pages/RegisterPage';
import { KanbanBoard } from '../src/components/kanban/KanbanBoard';
import { CreateTaskModal } from '../src/components/tasks/CreateTaskModal';
import { ErrorBanner, Skeleton } from '../src/components/ui';
import * as endpoints from '../src/services/endpoints';
import type { Task } from '../src/types';

function wrapWithProviders(ui: React.ReactElement, initialRoute = '/') {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <AuthProvider>
          <WorkspaceProvider>
            <MemoryRouter initialEntries={[initialRoute]}>{ui}</MemoryRouter>
          </WorkspaceProvider>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.restoreAllMocks();
  document.cookie = 'devtrack_csrf=; Max-Age=0; path=/';
});

describe('Authentication UI', () => {
  it('validates login form and displays API errors', async () => {
    const user = userEvent.setup();
    vi.spyOn(endpoints.authApi, 'login').mockRejectedValueOnce({
      response: { data: { error: { message: 'Invalid email or password' } } },
    });

    wrapWithProviders(<LoginPage />, '/login');

    await user.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/valid email/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText(/email address/i), 'test@devtrack.dev');
    await user.type(screen.getByLabelText(/password/i), 'WrongPass1!');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password');
  });

  it('fills demo credentials when clicking demo helper button', async () => {
    const user = userEvent.setup();
    wrapWithProviders(<LoginPage />, '/login');

    await user.click(screen.getByRole('button', { name: /fill owner/i }));
    expect(screen.getByLabelText(/email address/i)).toHaveValue('owner@devtrack.dev');
    expect(screen.getByLabelText(/password/i)).toHaveValue('Password123!');
  });

  it('validates registration password requirements', async () => {
    const user = userEvent.setup();
    wrapWithProviders(<RegisterPage />, '/register');

    await user.type(screen.getByLabelText(/full name/i), 'Sam Dev');
    await user.type(screen.getByLabelText(/work email/i), 'sam@devtrack.dev');
    await user.type(screen.getByLabelText(/password/i), 'short');
    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(await screen.findByText(/at least 8 characters/i)).toBeInTheDocument();
  });

  it('redirects unauthenticated users away from protected routes', async () => {
    wrapWithProviders(
      <Routes>
        <Route path="/login" element={<div>Login Screen</div>} />
        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<div>Secret Dashboard</div>} />
        </Route>
      </Routes>,
      '/dashboard'
    );

    expect(await screen.findByText('Login Screen')).toBeInTheDocument();
    expect(screen.queryByText('Secret Dashboard')).not.toBeInTheDocument();
  });
});

describe('Kanban Board', () => {
  const sampleTasks: Task[] = [
    {
      id: 't1',
      identifier: 'CORE-1',
      workspace_id: 'w1',
      project_id: 'p1',
      title: 'Implement Argon2id hashing',
      description: 'Security upgrade',
      priority: 'critical',
      status: 'in_progress',
      labels: ['security'],
      is_overdue: true,
      due_date: '2025-01-01T00:00:00Z',
      position: 0,
      comment_count: 2,
      created_at: '2025-01-01T00:00:00Z',
      updated_at: '2025-01-01T00:00:00Z',
      assignee: {
        id: 'u1',
        full_name: 'Alex Morgan',
        email: 'alex@devtrack.dev',
        avatar_color: '#4F46E5',
      },
    },
    {
      id: 't2',
      identifier: 'WEB-1',
      workspace_id: 'w1',
      project_id: 'p2',
      title: 'Build Kanban columns',
      description: '',
      priority: 'medium',
      status: 'done',
      labels: ['ui'],
      is_overdue: false,
      position: 0,
      comment_count: 0,
      created_at: '2025-01-01T00:00:00Z',
      updated_at: '2025-01-01T00:00:00Z',
    },
  ];

  it('renders all 5 columns, task metadata, and triggers quick-add callback', async () => {
    const user = userEvent.setup();
    const onAdd = vi.fn();
    const onMove = vi.fn();

    wrapWithProviders(
      <KanbanBoard tasks={sampleTasks} onMoveTask={onMove} onAddClick={onAdd} />
    );

    for (const colName of ['Backlog', 'Todo', 'In Progress', 'In Review', 'Done']) {
      expect(screen.getByText(colName)).toBeInTheDocument();
    }
    expect(screen.getByText('CORE-1')).toBeInTheDocument();
    expect(screen.getByText('Implement Argon2id hashing')).toBeInTheDocument();
    expect(screen.getByText('Critical')).toBeInTheDocument();
    expect(screen.getByText('WEB-1')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /add task to todo/i }));
    expect(onAdd).toHaveBeenCalledWith('todo');
  });
});

describe('Error, Loading, and Task Creation States', () => {
  it('renders error banner and triggers retry callback', async () => {
    const user = userEvent.setup();
    const retry = vi.fn();
    render(<ErrorBanner message="Network timeout" onRetry={retry} />);

    expect(screen.getByRole('alert')).toHaveTextContent('Network timeout');
    await user.click(screen.getByRole('button', { name: /try again/i }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it('renders loading skeleton placeholder', () => {
    const { container } = render(<Skeleton className="h-10 w-32" />);
    expect(container.firstChild).toHaveClass('animate-pulse');
  });

  it('validates and shows empty-project guidance in CreateTaskModal', async () => {
    vi.spyOn(endpoints.projectsApi, 'list').mockResolvedValue([]);
    vi.spyOn(endpoints.workspacesApi, 'listMembers').mockResolvedValue([]);
    const onClose = vi.fn();

    wrapWithProviders(
      <CreateTaskModal open={true} onClose={onClose} defaultStatus="todo" />
    );

    await waitFor(() => {
      expect(screen.getByText(/create a project first/i)).toBeInTheDocument();
    });
  });
});
