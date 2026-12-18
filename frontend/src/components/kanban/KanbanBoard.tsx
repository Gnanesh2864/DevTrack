import React from 'react';
import { Link } from 'react-router-dom';
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  closestCorners,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragStartEvent,
} from '@dnd-kit/core';
import { SortableContext, useSortable, verticalListSortingStrategy } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import { AlertTriangle, Calendar, MessageSquare, Plus } from 'lucide-react';
import {
  TASK_PRIORITY_META,
  TASK_STATUS_COLUMNS,
  cn,
  formatShortDate,
} from '../../utils/format';
import { Avatar, Badge } from '../ui';
import type { Task, TaskStatus } from '../../types';

function TaskCardContent({ task, isDragging }: { task: Task; isDragging?: boolean }) {
  const prio = TASK_PRIORITY_META[task.priority];
  return (
    <div
      className={cn(
        'group rounded-xl border border-slate-200/90 bg-white p-3.5 shadow-xs transition hover:border-indigo-300 hover:shadow-sm',
        isDragging && 'rotate-1 border-indigo-400 shadow-lg ring-2 ring-indigo-500/20'
      )}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="font-mono text-[11px] font-medium text-slate-500">{task.identifier}</span>
        <Badge className={prio.badgeClass}>
          <span className={cn('h-1.5 w-1.5 rounded-full', prio.dotClass)} />
          {prio.label}
        </Badge>
      </div>

      <Link
        to={`/tasks/${task.id}`}
        onClick={(e) => e.stopPropagation()}
        className="block text-sm leading-snug font-medium text-slate-900 hover:text-indigo-600"
      >
        {task.title}
      </Link>

      {task.labels.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1">
          {task.labels.slice(0, 3).map((label) => (
            <span
              key={label}
              className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600"
            >
              {label}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 flex items-center justify-between gap-2 border-t border-slate-100 pt-2.5">
        <div className="flex items-center gap-2">
          {task.due_date && (
            <span
              className={cn(
                'inline-flex items-center gap-1 text-[11px] font-medium',
                task.is_overdue ? 'text-rose-600' : 'text-slate-500'
              )}
            >
              {task.is_overdue ? (
                <AlertTriangle className="h-3 w-3" />
              ) : (
                <Calendar className="h-3 w-3" />
              )}
              {formatShortDate(task.due_date).replace(/, \d{4}$/, '')}
            </span>
          )}
          {task.comment_count > 0 && (
            <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
              <MessageSquare className="h-3 w-3" />
              {task.comment_count}
            </span>
          )}
        </div>
        {task.assignee ? (
          <Avatar name={task.assignee.full_name} color={task.assignee.avatar_color} size="xs" />
        ) : (
          <span className="text-[10px] text-slate-400">Unassigned</span>
        )}
      </div>
    </div>
  );
}

function SortableKanbanCard({ task }: { task: Task }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: task.id,
    data: { status: task.status, task },
  });

  const style: React.CSSProperties = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.35 : 1,
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...attributes}
      {...listeners}
      className="cursor-grab touch-none active:cursor-grabbing"
    >
      <TaskCardContent task={task} />
    </div>
  );
}

function KanbanColumn({
  id,
  label,
  dotColor,
  tasks,
  onAddClick,
}: {
  id: TaskStatus;
  label: string;
  dotColor: string;
  tasks: Task[];
  onAddClick: (status: TaskStatus) => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id });

  return (
    <div
      ref={setNodeRef}
      className={cn(
        'flex h-full min-h-[420px] w-[280px] shrink-0 flex-col rounded-2xl border border-slate-200/80 bg-slate-100/70 p-2.5 transition lg:w-auto lg:min-w-0 lg:flex-1',
        isOver && 'border-indigo-400 bg-indigo-50/50 ring-2 ring-indigo-500/20'
      )}
    >
      <div className="mb-2.5 flex items-center justify-between px-1.5 pt-0.5">
        <div className="flex items-center gap-2">
          <span className={cn('h-2 w-2 rounded-full', dotColor)} />
          <h3 className="text-xs font-semibold text-slate-800">{label}</h3>
          <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-slate-500 shadow-2xs">
            {tasks.length}
          </span>
        </div>
        <button
          type="button"
          onClick={() => onAddClick(id)}
          aria-label={`Add task to ${label}`}
          className="rounded-md p-1 text-slate-400 transition hover:bg-white hover:text-slate-700"
        >
          <Plus className="h-3.5 w-3.5" />
        </button>
      </div>

      <SortableContext items={tasks.map((t) => t.id)} strategy={verticalListSortingStrategy}>
        <div className="flex flex-1 flex-col gap-2.5 overflow-y-auto pb-1">
          {tasks.map((task) => (
            <SortableKanbanCard key={task.id} task={task} />
          ))}
          {tasks.length === 0 && (
            <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed border-slate-300/70 px-3 py-8 text-center text-xs text-slate-400">
              Drop tasks here
            </div>
          )}
        </div>
      </SortableContext>
    </div>
  );
}

export function KanbanBoard({
  tasks,
  onMoveTask,
  onAddClick,
}: {
  tasks: Task[];
  onMoveTask: (taskId: string, status: TaskStatus, position: number) => void;
  onAddClick: (status: TaskStatus) => void;
}) {
  const [activeTask, setActiveTask] = React.useState<Task | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 6 },
    })
  );

  const grouped = React.useMemo(() => {
    const map: Record<TaskStatus, Task[]> = {
      backlog: [],
      todo: [],
      in_progress: [],
      in_review: [],
      done: [],
    };
    for (const task of tasks) {
      map[task.status]?.push(task);
    }
    for (const key of Object.keys(map) as TaskStatus[]) {
      map[key].sort((a, b) => a.position - b.position);
    }
    return map;
  }, [tasks]);

  const handleDragStart = (event: DragStartEvent) => {
    const dragged = tasks.find((t) => t.id === event.active.id);
    setActiveTask(dragged ?? null);
  };

  const handleDragEnd = (event: DragEndEvent) => {
    setActiveTask(null);
    const { active, over } = event;
    if (!over) return;

    const draggedId = String(active.id);
    const overId = String(over.id);
    const draggedTask = tasks.find((t) => t.id === draggedId);
    if (!draggedTask) return;

    // Determine target column & position
    const isColumnDrop = TASK_STATUS_COLUMNS.some((c) => c.id === overId);
    let targetStatus: TaskStatus;
    let targetPosition: number;

    if (isColumnDrop) {
      targetStatus = overId as TaskStatus;
      targetPosition = grouped[targetStatus].filter((t) => t.id !== draggedId).length;
    } else {
      const overTask = tasks.find((t) => t.id === overId);
      if (!overTask) return;
      targetStatus = overTask.status;
      const columnTasks = grouped[targetStatus].filter((t) => t.id !== draggedId);
      const overIdx = columnTasks.findIndex((t) => t.id === overId);
      targetPosition = overIdx >= 0 ? overIdx : columnTasks.length;
    }

    if (draggedTask.status === targetStatus && draggedTask.position === targetPosition) {
      return;
    }

    onMoveTask(draggedId, targetStatus, targetPosition);
  };

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCorners}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
    >
      <div className="flex gap-3.5 overflow-x-auto pb-3">
        {TASK_STATUS_COLUMNS.map((col) => (
          <KanbanColumn
            key={col.id}
            id={col.id}
            label={col.label}
            dotColor={col.dotColor}
            tasks={grouped[col.id]}
            onAddClick={onAddClick}
          />
        ))}
      </div>
      <DragOverlay>
        {activeTask ? <TaskCardContent task={activeTask} isDragging /> : null}
      </DragOverlay>
    </DndContext>
  );
}
