import { useState, useEffect } from 'react';
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from '../ui/sheet';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { Avatar, AvatarFallback, AvatarImage } from '../ui/avatar';
import { Textarea } from '../ui/textarea';
import { ScrollArea } from '../ui/scroll-area';
import { Separator } from '../ui/separator';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../ui/tabs';
import { tasksApi, commentsApi, activityApi } from '../../lib/api';
import { cn, formatDate, formatRelativeTime, priorityConfig, statusConfig, isOverdue } from '../../lib/utils';
import { useAuth } from '../../context/AuthContext';
import {
  Calendar,
  Clock,
  User,
  Tag,
  MessageSquare,
  Send,
  Loader2,
  Trash2,
  Edit2,
  AlertTriangle,
  Activity,
} from 'lucide-react';
import { toast } from 'sonner';

export const TaskDetail = ({ open, onClose, taskId, onEdit, onDelete, onUpdate }) => {
  const { user } = useAuth();
  const [task, setTask] = useState(null);
  const [comments, setComments] = useState([]);
  const [activities, setActivities] = useState([]);
  const [newComment, setNewComment] = useState('');
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [activeTab, setActiveTab] = useState('comments');

  useEffect(() => {
    if (taskId && open) {
      fetchTask();
      fetchComments();
      fetchActivities();
    }
  }, [taskId, open]);

  const fetchTask = async () => {
    setLoading(true);
    try {
      const response = await tasksApi.getOne(taskId);
      setTask(response.data);
    } catch (error) {
      toast.error('Failed to load task');
    } finally {
      setLoading(false);
    }
  };

  const fetchComments = async () => {
    try {
      const response = await commentsApi.getAll(taskId);
      setComments(response.data);
    } catch (error) {
      console.error('Failed to fetch comments:', error);
    }
  };

  const fetchActivities = async () => {
    try {
      const response = await activityApi.getTaskActivity(taskId);
      setActivities(response.data);
    } catch (error) {
      console.error('Failed to fetch activities:', error);
    }
  };

  const handleSendComment = async () => {
    if (!newComment.trim()) return;

    setSending(true);
    try {
      const response = await commentsApi.create(taskId, { content: newComment });
      setComments([...comments, response.data]);
      setNewComment('');
      toast.success('Comment added');
      fetchActivities(); // Refresh activity log
    } catch (error) {
      toast.error('Failed to add comment');
    } finally {
      setSending(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm('Are you sure you want to delete this task?')) return;

    try {
      await tasksApi.delete(taskId);
      toast.success('Task deleted');
      onDelete?.();
      onClose();
    } catch (error) {
      toast.error('Failed to delete task');
    }
  };

  if (!task && loading) {
    return (
      <Sheet open={open} onOpenChange={onClose}>
        <SheetContent className="w-full sm:max-w-lg bg-card border-border">
          <div className="flex items-center justify-center h-full">
            <Loader2 className="w-8 h-8 animate-spin text-primary" />
          </div>
        </SheetContent>
      </Sheet>
    );
  }

  if (!task) return null;

  const priority = priorityConfig[task.priority] || priorityConfig.medium;
  const status = statusConfig[task.status] || statusConfig.todo;
  const overdue = isOverdue(task.due_date) && task.status !== 'done';

  return (
    <Sheet open={open} onOpenChange={onClose}>
      <SheetContent
        className="w-full sm:max-w-lg bg-card border-border p-0 flex flex-col"
        data-testid="task-detail-sheet"
      >
        <SheetHeader className="p-6 pb-0">
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <SheetTitle className="text-xl pr-8">{task.title}</SheetTitle>
              <div className="flex items-center gap-2 mt-2">
                <Badge variant="outline" className={cn('text-xs', status.class)}>
                  {status.label}
                </Badge>
                <Badge variant="outline" className={cn('text-xs', priority.class)}>
                  {priority.label}
                </Badge>
              </div>
            </div>
            <div className="flex gap-1">
              <Button
                variant="ghost"
                size="icon"
                onClick={() => onEdit?.(task)}
                data-testid="edit-task-btn"
              >
                <Edit2 className="w-4 h-4" />
              </Button>
              <Button
                variant="ghost"
                size="icon"
                className="text-destructive hover:text-destructive"
                onClick={handleDelete}
                data-testid="delete-task-btn"
              >
                <Trash2 className="w-4 h-4" />
              </Button>
            </div>
          </div>
        </SheetHeader>

        <ScrollArea className="flex-1 px-6">
          {/* Description */}
          {task.description && (
            <div className="mt-4">
              <p className="text-sm text-muted-foreground">{task.description}</p>
            </div>
          )}

          {/* Meta Info */}
          <div className="mt-6 space-y-3">
            {task.due_date && (
              <div className={cn('flex items-center gap-3 text-sm', overdue && 'text-rose-400')}>
                <Calendar className="w-4 h-4 text-muted-foreground" />
                <span>Due: {formatDate(task.due_date)}</span>
                {overdue && <AlertTriangle className="w-4 h-4" />}
              </div>
            )}

            {task.category && (
              <div className="flex items-center gap-3 text-sm">
                <Tag className="w-4 h-4 text-muted-foreground" />
                <span>{task.category}</span>
              </div>
            )}

            {task.assignee_name && (
              <div className="flex items-center gap-3 text-sm">
                <User className="w-4 h-4 text-muted-foreground" />
                <div className="flex items-center gap-2">
                  <Avatar className="w-5 h-5">
                    <AvatarImage
                      src={`https://api.dicebear.com/7.x/initials/svg?seed=${task.assignee_name}`}
                    />
                    <AvatarFallback className="text-[10px]">
                      {task.assignee_name.charAt(0)}
                    </AvatarFallback>
                  </Avatar>
                  <span>{task.assignee_name}</span>
                </div>
              </div>
            )}

            <div className="flex items-center gap-3 text-sm text-muted-foreground">
              <Clock className="w-4 h-4" />
              <span>Created {formatRelativeTime(task.created_at)}</span>
            </div>
          </div>

          <Separator className="my-6" />

          {/* Tabs for Comments and Activity */}
          <Tabs value={activeTab} onValueChange={setActiveTab} className="pb-6">
            <TabsList className="w-full grid grid-cols-2">
              <TabsTrigger value="comments" className="gap-2">
                <MessageSquare className="w-4 h-4" />
                Comments ({comments.length})
              </TabsTrigger>
              <TabsTrigger value="activity" className="gap-2">
                <Activity className="w-4 h-4" />
                Activity
              </TabsTrigger>
            </TabsList>

            <TabsContent value="comments" className="mt-4">
              {comments.length === 0 ? (
                <p className="text-sm text-muted-foreground text-center py-4">
                  No comments yet
                </p>
              ) : (
                <div className="space-y-4">
                  {comments.map((comment) => (
                    <div
                      key={comment.id}
                      className="flex gap-3 animate-fade-in"
                      data-testid={`comment-${comment.id}`}
                    >
                      <Avatar className="w-8 h-8 flex-shrink-0">
                        <AvatarImage src={comment.user_avatar} />
                        <AvatarFallback className="text-xs bg-secondary">
                          {comment.user_name?.charAt(0)?.toUpperCase()}
                        </AvatarFallback>
                      </Avatar>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium">{comment.user_name}</span>
                          <span className="text-xs text-muted-foreground">
                            {formatRelativeTime(comment.created_at)}
                          </span>
                        </div>
                        <p className="text-sm text-muted-foreground mt-1">
                          {comment.content}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </TabsContent>

            <TabsContent value="activity" className="mt-4">
              {activities.length === 0 ? (
                <p className="text-sm text-muted-foreground text-center py-4">
                  No activity yet
                </p>
              ) : (
                <div className="space-y-3">
                  {activities.map((activity) => (
                    <div
                      key={activity.id}
                      className="flex gap-3 text-sm animate-fade-in"
                      data-testid={`activity-${activity.id}`}
                    >
                      <div className="w-2 h-2 rounded-full bg-primary mt-2 flex-shrink-0" />
                      <div className="flex-1 min-w-0">
                        <p>
                          <span className="font-medium">{activity.user_name}</span>
                          {' '}{activity.action}
                        </p>
                        {activity.details && (
                          <p className="text-muted-foreground text-xs mt-0.5 truncate">
                            {activity.details}
                          </p>
                        )}
                        <p className="text-xs text-muted-foreground mt-1">
                          {formatRelativeTime(activity.created_at)}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </TabsContent>
          </Tabs>
        </ScrollArea>

        {/* Comment Input */}
        <div className="p-4 border-t border-border">
          <div className="flex gap-2">
            <Textarea
              placeholder="Add a comment..."
              value={newComment}
              onChange={(e) => setNewComment(e.target.value)}
              className="bg-secondary/50 border-transparent min-h-[60px] resize-none"
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSendComment();
                }
              }}
              data-testid="comment-input"
            />
            <Button
              size="icon"
              disabled={!newComment.trim() || sending}
              onClick={handleSendComment}
              className="h-[60px] bg-primary hover:brightness-110"
              data-testid="send-comment-btn"
            >
              {sending ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-4 h-4" />
              )}
            </Button>
          </div>
        </div>
      </SheetContent>
    </Sheet>
  );
};
