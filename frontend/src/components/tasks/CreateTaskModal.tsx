import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { projectsApi, tasksApi, workspacesApi } from '../../services/endpoints';
import { useWorkspace } from '../../context/WorkspaceContext';
import { useToast } from '../../context/ToastContext';
import { extractApiError } from '../../utils/format';
import { Button, Input, Modal, Select, Textarea } from '../ui';
import type { TaskPriority, TaskStatus } from '../../types';

const createTaskSchema = z.object({
  project_id: z.string().min(1, 'Please select a project'),
  title: z.string().min(2, 'Title must be at least 2 characters').max(160),
  description: z.string().max(5000).optional(),
  status: z.enum(['backlog', 'todo', 'in_progress', 'in_review', 'done']),
  priority: z.enum(['low', 'medium', 'high', 'critical']),
  assignee_id: z.string().optional(),
  due_date: z.string().optional(),
  labels: z.string().optional(),
});

type CreateTaskFormValues = z.infer<typeof createTaskSchema>;

export function CreateTaskModal({
  open,
  onClose,
  defaultProjectId,
  defaultStatus = 'todo',
}: {
  open: boolean;
  onClose: () => void;
  defaultProjectId?: string;
  defaultStatus?: TaskStatus;
}) {
  const { activeWorkspaceId } = useWorkspace();
  const queryClient = useQueryClient();
  const toast = useToast();
  const [serverError, setServerError] = useState<string | null>(null);

  const { data: projectsData } = useQuery({
    queryKey: ['projects', activeWorkspaceId],
    queryFn: () => projectsApi.list(activeWorkspaceId!),
    enabled: !!activeWorkspaceId && open,
  });
  const projects = projectsData ?? [];

  const { data: membersData } = useQuery({
    queryKey: ['workspace-members', activeWorkspaceId],
    queryFn: () => workspacesApi.listMembers(activeWorkspaceId!),
    enabled: !!activeWorkspaceId && open,
  });
  const members = membersData ?? [];

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CreateTaskFormValues>({
    resolver: zodResolver(createTaskSchema),
    defaultValues: {
      project_id: defaultProjectId || '',
      title: '',
      description: '',
      status: defaultStatus,
      priority: 'medium',
      assignee_id: '',
      due_date: '',
      labels: '',
    },
  });

  const firstProjectId = projects[0]?.id || '';

  useEffect(() => {
    if (open) {
      setServerError(null);
      reset({
        project_id: defaultProjectId || firstProjectId,
        title: '',
        description: '',
        status: defaultStatus,
        priority: 'medium',
        assignee_id: '',
        due_date: '',
        labels: '',
      });
    }
  }, [open, defaultProjectId, defaultStatus, firstProjectId, reset]);

  const mutation = useMutation({
    mutationFn: (values: CreateTaskFormValues) =>
      tasksApi.create({
        project_id: values.project_id,
        title: values.title.trim(),
        description: values.description?.trim() || '',
        status: values.status as TaskStatus,
        priority: values.priority as TaskPriority,
        assignee_id: values.assignee_id || null,
        due_date: values.due_date ? new Date(`${values.due_date}T23:59:59Z`).toISOString() : null,
        labels: values.labels
          ? values.labels
              .split(',')
              .map((l) => l.trim().toLowerCase())
              .filter(Boolean)
          : [],
      }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      queryClient.invalidateQueries({ queryKey: ['activities'] });
      toast.success(`Created ${created.identifier}`, created.title);
      onClose();
    },
    onError: (err) => setServerError(extractApiError(err, 'Failed to create task')),
  });

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create Task"
      subtitle="Add a new issue or task to your project board."
    >
      {projects.length === 0 ? (
        <div className="py-4 text-center text-sm text-slate-600">
          Create a project first before adding tasks to this workspace.
        </div>
      ) : (
        <form onSubmit={handleSubmit((vals) => mutation.mutate(vals))} className="space-y-4">
          {serverError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {serverError}
            </div>
          )}

          <Select label="Project" error={errors.project_id?.message} {...register('project_id')}>
            <option value="">Select a project...</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.key} — {p.name}
              </option>
            ))}
          </Select>

          <Input
            label="Task Title"
            placeholder="e.g. Implement webhook retry backoff"
            error={errors.title?.message}
            {...register('title')}
          />

          <Textarea
            label="Description"
            rows={3}
            placeholder="Add context, acceptance criteria, or technical notes..."
            error={errors.description?.message}
            {...register('description')}
          />

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Select label="Status" {...register('status')}>
              <option value="backlog">Backlog</option>
              <option value="todo">Todo</option>
              <option value="in_progress">In Progress</option>
              <option value="in_review">In Review</option>
              <option value="done">Done</option>
            </Select>

            <Select label="Priority" {...register('priority')}>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </Select>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Select label="Assignee" {...register('assignee_id')}>
              <option value="">Unassigned</option>
              {members.map((m) => (
                <option key={m.user.id} value={m.user.id}>
                  {m.user.full_name}
                </option>
              ))}
            </Select>

            <Input label="Due Date" type="date" {...register('due_date')} />
          </div>

          <Input
            label="Labels (comma-separated)"
            placeholder="frontend, bug, q4"
            {...register('labels')}
          />

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-4">
            <Button type="button" variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" loading={mutation.isPending}>
              Create Task
            </Button>
          </div>
        </form>
      )}
    </Modal>
  );
}
