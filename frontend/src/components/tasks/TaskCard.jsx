import { Avatar, AvatarFallback, AvatarImage } from '../ui/avatar';
import { Badge } from '../ui/badge';
import { Calendar, MessageSquare } from 'lucide-react';
import { cn, formatDate, isOverdue, priorityConfig, statusConfig } from '../../lib/utils';

export const TaskCard = ({ task, onClick }) => {
  const priority = priorityConfig[task.priority] || priorityConfig.medium;
  const status = statusConfig[task.status] || statusConfig.todo;
  const overdue = isOverdue(task.due_date) && task.status !== 'done';

  return (
    <div
      className="task-item animate-fade-in group"
      onClick={() => onClick?.(task)}
      data-testid={`task-card-${task.id}`}
    >
      {/* Priority Indicator */}
      <div
        className={cn(
          'w-1 h-12 rounded-full flex-shrink-0',
          task.priority === 'urgent' && 'bg-rose-500',
          task.priority === 'high' && 'bg-amber-500',
          task.priority === 'medium' && 'bg-blue-500',
          task.priority === 'low' && 'bg-emerald-500'
        )}
      />

      {/* Main Content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h4 className="font-medium truncate group-hover:text-primary transition-colors">
              {task.title}
            </h4>
            {task.description && (
              <p className="text-sm text-muted-foreground truncate mt-0.5">
                {task.description}
              </p>
            )}
          </div>
          <Badge
            variant="outline"
            className={cn('flex-shrink-0 text-xs', status.class)}
            data-testid={`task-status-${task.id}`}
          >
            {status.label}
          </Badge>
        </div>

        {/* Meta */}
        <div className="flex items-center gap-4 mt-2 text-xs text-muted-foreground">
          {task.category && (
            <Badge variant="outline" className="text-xs font-normal">
              {task.category}
            </Badge>
          )}
          
          {task.due_date && (
            <span className={cn('flex items-center gap-1', overdue && 'text-rose-400')}>
              <Calendar className="w-3 h-3" />
              {formatDate(task.due_date)}
              {overdue && ' (Overdue)'}
            </span>
          )}

          {task.comments_count > 0 && (
            <span className="flex items-center gap-1">
              <MessageSquare className="w-3 h-3" />
              {task.comments_count}
            </span>
          )}

          <Badge
            variant="outline"
            className={cn('text-xs', priority.class)}
          >
            {priority.label}
          </Badge>
        </div>
      </div>

      {/* Assignee */}
      {task.assignee_name && (
        <Avatar className="w-8 h-8 flex-shrink-0">
          <AvatarImage
            src={`https://api.dicebear.com/7.x/initials/svg?seed=${task.assignee_name}`}
            alt={task.assignee_name}
          />
          <AvatarFallback className="text-xs bg-secondary">
            {task.assignee_name.charAt(0).toUpperCase()}
          </AvatarFallback>
        </Avatar>
      )}
    </div>
  );
};
