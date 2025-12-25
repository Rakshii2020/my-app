import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Header } from '../components/layout/Header';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Progress } from '../components/ui/progress';
import { Badge } from '../components/ui/badge';
import { TaskCard } from '../components/tasks/TaskCard';
import { TaskModal } from '../components/tasks/TaskModal';
import { TaskDetail } from '../components/tasks/TaskDetail';
import { analyticsApi, tasksApi } from '../lib/api';
import { cn, statusConfig } from '../lib/utils';
import {
  Plus,
  CheckCircle2,
  Clock,
  AlertTriangle,
  ListTodo,
  TrendingUp,
  ArrowRight,
  Loader2,
} from 'lucide-react';

export default function DashboardPage() {
  const navigate = useNavigate();
  const [analytics, setAnalytics] = useState(null);
  const [recentTasks, setRecentTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [taskModalOpen, setTaskModalOpen] = useState(false);
  const [selectedTask, setSelectedTask] = useState(null);
  const [detailOpen, setDetailOpen] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [analyticsRes, tasksRes] = await Promise.all([
        analyticsApi.get(),
        tasksApi.getAll(),
      ]);
      setAnalytics(analyticsRes.data);
      setRecentTasks(tasksRes.data.slice(0, 5));
    } catch (error) {
      console.error('Failed to fetch dashboard data:', error);
    } finally {
      setLoading(false);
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

  const completionRate = analytics
    ? Math.round((analytics.completed_tasks / (analytics.total_tasks || 1)) * 100)
    : 0;

  const statCards = [
    {
      icon: ListTodo,
      label: 'Total Tasks',
      value: analytics?.total_tasks || 0,
      color: 'text-blue-400',
      bgColor: 'bg-blue-500/10',
    },
    {
      icon: CheckCircle2,
      label: 'Completed',
      value: analytics?.completed_tasks || 0,
      color: 'text-emerald-400',
      bgColor: 'bg-emerald-500/10',
    },
    {
      icon: Clock,
      label: 'In Progress',
      value: analytics?.in_progress_tasks || 0,
      color: 'text-purple-400',
      bgColor: 'bg-purple-500/10',
    },
    {
      icon: AlertTriangle,
      label: 'Overdue',
      value: analytics?.overdue_tasks || 0,
      color: 'text-rose-400',
      bgColor: 'bg-rose-500/10',
    },
  ];

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div data-testid="dashboard-page">
      <Header title="Dashboard" />

      <div className="p-6 md:p-8 lg:p-12 space-y-8">
        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {statCards.map((stat, index) => (
            <Card
              key={stat.label}
              className="stat-card border border-border/50"
              style={{ animationDelay: `${index * 50}ms` }}
              data-testid={`stat-${stat.label.toLowerCase().replace(' ', '-')}`}
            >
              <CardContent className="p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="stat-card-label">{stat.label}</p>
                    <p className={cn('stat-card-value mt-1', stat.color)}>
                      {stat.value}
                    </p>
                  </div>
                  <div className={cn('p-3 rounded-lg', stat.bgColor)}>
                    <stat.icon className={cn('w-6 h-6', stat.color)} />
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        {/* Main Content Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Progress Card */}
          <Card className="border border-border/50">
            <CardHeader className="pb-3">
              <CardTitle className="text-lg flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-primary" />
                Completion Rate
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="flex items-end justify-between">
                  <span className="text-4xl font-bold tracking-tight text-primary">
                    {completionRate}%
                  </span>
                  <span className="text-sm text-muted-foreground">
                    {analytics?.completed_tasks} of {analytics?.total_tasks} tasks
                  </span>
                </div>
                <Progress value={completionRate} className="h-2" />
                
                {/* Status Breakdown */}
                <div className="space-y-2 pt-4">
                  {Object.entries(analytics?.tasks_by_status || {}).map(([status, count]) => {
                    const config = statusConfig[status] || statusConfig.todo;
                    return (
                      <div key={status} className="flex items-center justify-between text-sm">
                        <Badge variant="outline" className={cn('text-xs', config.class)}>
                          {config.label}
                        </Badge>
                        <span className="text-muted-foreground">{count}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Recent Tasks */}
          <Card className="lg:col-span-2 border border-border/50">
            <CardHeader className="pb-3 flex flex-row items-center justify-between">
              <CardTitle className="text-lg">Recent Tasks</CardTitle>
              <div className="flex gap-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => navigate('/tasks')}
                  data-testid="view-all-tasks-btn"
                >
                  View All
                  <ArrowRight className="w-4 h-4 ml-1" />
                </Button>
                <Button
                  size="sm"
                  onClick={() => {
                    setSelectedTask(null);
                    setTaskModalOpen(true);
                  }}
                  className="bg-primary hover:brightness-110"
                  data-testid="create-task-btn"
                >
                  <Plus className="w-4 h-4 mr-1" />
                  New Task
                </Button>
              </div>
            </CardHeader>
            <CardContent className="p-0">
              {recentTasks.length === 0 ? (
                <div className="p-8 text-center text-muted-foreground">
                  <ListTodo className="w-12 h-12 mx-auto mb-3 opacity-50" />
                  <p>No tasks yet. Create your first task!</p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {recentTasks.map((task) => (
                    <TaskCard
                      key={task.id}
                      task={task}
                      onClick={handleTaskClick}
                    />
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Priority Breakdown */}
        <Card className="border border-border/50">
          <CardHeader className="pb-3">
            <CardTitle className="text-lg">Tasks by Priority</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {['low', 'medium', 'high', 'urgent'].map((priority) => {
                const count = analytics?.tasks_by_priority?.[priority] || 0;
                const colors = {
                  low: 'bg-emerald-500',
                  medium: 'bg-blue-500',
                  high: 'bg-amber-500',
                  urgent: 'bg-rose-500',
                };
                return (
                  <div
                    key={priority}
                    className="p-4 rounded-lg border border-border/50 text-center"
                  >
                    <div
                      className={cn('w-3 h-3 rounded-full mx-auto mb-2', colors[priority])}
                    />
                    <p className="text-2xl font-bold">{count}</p>
                    <p className="text-xs text-muted-foreground uppercase tracking-wider">
                      {priority}
                    </p>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Modals */}
      <TaskModal
        open={taskModalOpen}
        onClose={() => {
          setTaskModalOpen(false);
          setSelectedTask(null);
        }}
        task={selectedTask}
        onSuccess={fetchData}
      />

      <TaskDetail
        open={detailOpen}
        onClose={() => {
          setDetailOpen(false);
          setSelectedTask(null);
        }}
        taskId={selectedTask?.id}
        onEdit={handleEditTask}
        onDelete={fetchData}
      />
    </div>
  );
}
