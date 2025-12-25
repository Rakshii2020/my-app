import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}

export function formatDate(dateString) {
  if (!dateString) return '';
  const date = new Date(dateString);
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function formatRelativeTime(dateString) {
  if (!dateString) return '';
  const date = new Date(dateString);
  const now = new Date();
  const diff = now - date;
  
  const minutes = Math.floor(diff / 60000);
  const hours = Math.floor(diff / 3600000);
  const days = Math.floor(diff / 86400000);
  
  if (minutes < 1) return 'Just now';
  if (minutes < 60) return `${minutes}m ago`;
  if (hours < 24) return `${hours}h ago`;
  if (days < 7) return `${days}d ago`;
  
  return formatDate(dateString);
}

export function isOverdue(dueDate) {
  if (!dueDate) return false;
  return new Date(dueDate) < new Date();
}

export const priorityConfig = {
  low: { label: 'Low', class: 'priority-low' },
  medium: { label: 'Medium', class: 'priority-medium' },
  high: { label: 'High', class: 'priority-high' },
  urgent: { label: 'Urgent', class: 'priority-urgent' },
};

export const statusConfig = {
  todo: { label: 'To Do', class: 'status-todo' },
  in_progress: { label: 'In Progress', class: 'status-in_progress' },
  review: { label: 'Review', class: 'status-review' },
  done: { label: 'Done', class: 'status-done' },
};
