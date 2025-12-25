import { useState, useEffect } from 'react';
import { Header } from '../components/layout/Header';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Badge } from '../components/ui/badge';
import { TaskModal } from '../components/tasks/TaskModal';
import { TaskDetail } from '../components/tasks/TaskDetail';
import { tasksApi } from '../lib/api';
import { cn, priorityConfig, statusConfig } from '../lib/utils';
import { Plus, GripVertical, Loader2 } from 'lucide-react';
import { toast } from 'sonner';

const columns = [
  { id: 'todo', title: 'To Do', color: 'bg-zinc-500' },
  { id: 'in_progress', title: 'In Progress', color: 'bg-blue-500' },
  { id: 'review', title: 'Review', color: 'bg-purple-500' },
  { id: 'done', title: 'Done', color: 'bg-emerald-500' },
];

export default function KanbanPage() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [taskModalOpen, setTaskModalOpen] = useState(false);
  const [selectedTask, setSelectedTask] = useState(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [draggingTask, setDraggingTask] = useState(null);

  useEffect(() => {
    fetchTasks();
  }, []);

  const fetchTasks = async () => {
    setLoading(true);
    try {
      const response = await tasksApi.getAll();
      setTasks(response.data);
    } catch (error) {
      toast.error('Failed to fetch tasks');
    } finally {
      setLoading(false);
    }
  };

  const handleDragStart = (e, task) => {
    setDraggingTask(task);
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', task.id);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
  };

  const handleDrop = async (e, newStatus) => {
    e.preventDefault();
    if (!draggingTask || draggingTask.status === newStatus) {
      setDraggingTask(null);
      return;
    }

    const taskId = draggingTask.id;
    const oldStatus = draggingTask.status;

    // Optimistic update
    setTasks((prev) =>
      prev.map((t) => (t.id === taskId ? { ...t, status: newStatus } : t))
    );
    setDraggingTask(null);

    try {
      await tasksApi.update(taskId, { status: newStatus });
      toast.success(`Task moved to ${columns.find((c) => c.id === newStatus)?.title}`);
    } catch (error) {
      // Revert on error
      setTasks((prev) =>
        prev.map((t) => (t.id === taskId ? { ...t, status: oldStatus } : t))
      );
      toast.error('Failed to update task');
    }
  };

  const handleTaskClick = (task) => {
    setSelectedTask(task);
    setDetailOpen(true);
  };

  const handleEditTask = (task) => {
    setDetailOpen(false);
    setSelectedTask(task);
    setTaskModalOpen(true);
  };

  const getTasksByStatus = (status) => tasks.filter((t) => t.status === status);

  if (loading) {
    return (
      <div data-testid="kanban-page">
        <Header title="Kanban Board" />
        <div className="flex-1 flex items-center justify-center p-12">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
        </div>
      </div>
    );
  }

  return (
    <div data-testid="kanban-page">
      <Header title="Kanban Board" />

      <div className="p-6 md:p-8">
        {/* Header Actions */}
        <div className="flex justify-end mb-6">
          <Button
            onClick={() => {
              setSelectedTask(null);
              setTaskModalOpen(true);
            }}
            className="bg-primary hover:brightness-110"
            data-testid="kanban-new-task-btn"
          >
            <Plus className="w-4 h-4 mr-2" />
            New Task
          </Button>
        </div>

        {/* Kanban Board */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 min-h-[600px]">
          {columns.map((column) => (
            <div
              key={column.id}
              className="flex flex-col"
              onDragOver={handleDragOver}
              onDrop={(e) => handleDrop(e, column.id)}
              data-testid={`kanban-column-${column.id}`}
            >
              {/* Column Header */}
              <div className="flex items-center gap-2 mb-3">
                <div className={cn('w-3 h-3 rounded-full', column.color)} />
                <h3 className="font-semibold">{column.title}</h3>
                <Badge variant="outline" className="ml-auto">
                  {getTasksByStatus(column.id).length}
                </Badge>
              </div>

              {/* Tasks Container */}
              <Card className={cn(
                'flex-1 border border-border/50 bg-secondary/20 min-h-[500px] transition-colors',
                draggingTask && 'border-primary/50'
              )}>
                <CardContent className="p-2 space-y-2">
                  {getTasksByStatus(column.id).map((task) => {
                    const priority = priorityConfig[task.priority];
                    return (
                      <div
                        key={task.id}
                        draggable
                        onDragStart={(e) => handleDragStart(e, task)}
                        onClick={() => handleTaskClick(task)}
                        className={cn(
                          'bg-card border border-border rounded-lg p-3 cursor-grab active:cursor-grabbing',
                          'hover:border-primary/50 transition-all group animate-fade-in',
                          draggingTask?.id === task.id && 'opacity-50'
                        )}
                        data-testid={`kanban-task-${task.id}`}
                      >
                        <div className="flex items-start gap-2">
                          <GripVertical className="w-4 h-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity mt-0.5 flex-shrink-0" />
                          <div className="flex-1 min-w-0">
                            <h4 className="font-medium text-sm truncate group-hover:text-primary transition-colors">
                              {task.title}
                            </h4>
                            {task.description && (
                              <p className="text-xs text-muted-foreground truncate mt-1">
                                {task.description}
                              </p>
                            )}
                            <div className="flex items-center gap-2 mt-2">
                              <Badge
                                variant="outline"
                                className={cn('text-[10px] px-1.5 py-0', priority?.class)}
                              >
                                {priority?.label}
                              </Badge>
                              {task.category && (
                                <Badge variant="outline" className="text-[10px] px-1.5 py-0">
                                  {task.category}
                                </Badge>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    );
                  })}

                  {getTasksByStatus(column.id).length === 0 && (
                    <div className="h-20 flex items-center justify-center text-muted-foreground text-sm">
                      Drop tasks here
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          ))}
        </div>
      </div>

      {/* Modals */}
      <TaskModal
        open={taskModalOpen}
        onClose={() => {
          setTaskModalOpen(false);
          setSelectedTask(null);
        }}
        task={selectedTask}
        onSuccess={fetchTasks}
      />

      <TaskDetail
        open={detailOpen}
        onClose={() => {
          setDetailOpen(false);
          setSelectedTask(null);
        }}
        taskId={selectedTask?.id}
        onEdit={handleEditTask}
        onDelete={fetchTasks}
      />
    </div>
  );
}
