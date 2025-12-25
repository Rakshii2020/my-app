import { useState, useEffect } from 'react';
import { Header } from '../components/layout/Header';
import { Card, CardContent } from '../components/ui/card';
import { Avatar, AvatarFallback, AvatarImage } from '../components/ui/avatar';
import { Badge } from '../components/ui/badge';
import { usersApi, tasksApi } from '../lib/api';
import { formatDate } from '../lib/utils';
import { Users, Mail, Calendar, ListTodo, Loader2 } from 'lucide-react';

export default function TeamPage() {
  const [users, setUsers] = useState([]);
  const [userTasks, setUserTasks] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [usersRes, tasksRes] = await Promise.all([
        usersApi.getAll(),
        tasksApi.getAll(),
      ]);
      
      setUsers(usersRes.data);
      
      // Calculate tasks per user
      const taskCounts = {};
      tasksRes.data.forEach((task) => {
        if (task.assignee_id) {
          if (!taskCounts[task.assignee_id]) {
            taskCounts[task.assignee_id] = { total: 0, completed: 0 };
          }
          taskCounts[task.assignee_id].total++;
          if (task.status === 'done') {
            taskCounts[task.assignee_id].completed++;
          }
        }
      });
      setUserTasks(taskCounts);
    } catch (error) {
      console.error('Failed to fetch team data:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div data-testid="team-page">
        <Header title="Team" />
        <div className="flex-1 flex items-center justify-center p-12">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
        </div>
      </div>
    );
  }

  return (
    <div data-testid="team-page">
      <Header title="Team" />

      <div className="p-6 md:p-8 lg:p-12 space-y-6">
        {/* Header Stats */}
        <div className="flex items-center gap-4 mb-8">
          <div className="p-3 rounded-lg bg-primary/10">
            <Users className="w-6 h-6 text-primary" />
          </div>
          <div>
            <h2 className="text-2xl font-bold">{users.length} Team Members</h2>
            <p className="text-muted-foreground">Collaborating on tasks</p>
          </div>
        </div>

        {/* Team Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {users.map((user, index) => {
            const tasks = userTasks[user.id] || { total: 0, completed: 0 };
            return (
              <Card
                key={user.id}
                className="border border-border/50 hover-lift animate-fade-in"
                style={{ animationDelay: `${index * 50}ms` }}
                data-testid={`team-member-${user.id}`}
              >
                <CardContent className="p-6">
                  <div className="flex items-start gap-4">
                    <Avatar className="w-14 h-14">
                      <AvatarImage src={user.avatar} alt={user.name} />
                      <AvatarFallback className="text-lg bg-secondary">
                        {user.name?.charAt(0)?.toUpperCase()}
                      </AvatarFallback>
                    </Avatar>
                    <div className="flex-1 min-w-0">
                      <h3 className="font-semibold truncate">{user.name}</h3>
                      <p className="text-sm text-muted-foreground truncate flex items-center gap-1">
                        <Mail className="w-3 h-3" />
                        {user.email}
                      </p>
                    </div>
                  </div>

                  <div className="mt-4 pt-4 border-t border-border/50 space-y-3">
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground flex items-center gap-1">
                        <ListTodo className="w-4 h-4" />
                        Assigned Tasks
                      </span>
                      <Badge variant="outline">{tasks.total}</Badge>
                    </div>
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Completed</span>
                      <Badge variant="outline" className="bg-emerald-500/10 text-emerald-400 border-emerald-500/30">
                        {tasks.completed}
                      </Badge>
                    </div>
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground flex items-center gap-1">
                        <Calendar className="w-4 h-4" />
                        Joined
                      </span>
                      <span className="text-xs">{formatDate(user.created_at)}</span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>

        {users.length === 0 && (
          <div className="text-center py-12 text-muted-foreground">
            <Users className="w-16 h-16 mx-auto mb-4 opacity-50" />
            <h3 className="text-lg font-medium mb-2">No team members yet</h3>
            <p className="text-sm">Invite your team to start collaborating</p>
          </div>
        )}
      </div>
    </div>
  );
}
