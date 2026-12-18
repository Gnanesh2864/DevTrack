import { useEffect, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { authApi } from '../services/endpoints';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { cn, extractApiError, formatShortDate } from '../utils/format';
import { Avatar, Button, Card, Input } from '../components/ui';

const COLORS = [
  '#4F46E5',
  '#2563EB',
  '#0891B2',
  '#059669',
  '#D97706',
  '#DC2626',
  '#7C3AED',
  '#DB2777',
];

export function ProfilePage() {
  const { user, setUser } = useAuth();
  const toast = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [jobTitle, setJobTitle] = useState(user?.job_title || '');
  const [avatarColor, setAvatarColor] = useState(user?.avatar_color || COLORS[0]);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setJobTitle(user.job_title || '');
      setAvatarColor(user.avatar_color);
    }
  }, [user]);

  const mutation = useMutation({
    mutationFn: () =>
      authApi.updateProfile({
        full_name: fullName.trim(),
        job_title: jobTitle.trim(),
        avatar_color: avatarColor,
      }),
    onSuccess: (updated) => {
      setUser(updated);
      toast.success('Profile updated');
    },
    onError: (err) => toast.error('Update failed', extractApiError(err)),
  });

  if (!user) return null;

  return (
    <div className="mx-auto max-w-2xl space-y-6 animate-fade-in">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900">Profile</h1>
        <p className="text-sm text-slate-500">
          Update how your name, role title, and avatar appear across DevTrack.
        </p>
      </div>

      <Card className="p-6">
        <div className="mb-6 flex items-center gap-4 border-b border-slate-100 pb-5">
          <Avatar name={fullName || user.full_name} color={avatarColor} size="lg" />
          <div>
            <h2 className="text-base font-semibold text-slate-900">{user.full_name}</h2>
            <p className="text-xs text-slate-500">{user.email}</p>
            <p className="mt-1 text-[11px] text-slate-400">
              Member since {formatShortDate(user.created_at)}
            </p>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            mutation.mutate();
          }}
          className="space-y-4"
        >
          <Input
            label="Full name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
          />
          <Input label="Email address" value={user.email} disabled />
          <Input
            label="Job title"
            placeholder="e.g. Senior Backend Engineer"
            value={jobTitle}
            onChange={(e) => setJobTitle(e.target.value)}
          />

          <div>
            <label className="mb-2 block text-xs font-medium text-slate-700">Avatar color</label>
            <div className="flex flex-wrap gap-2">
              {COLORS.map((hex) => (
                <button
                  key={hex}
                  type="button"
                  onClick={() => setAvatarColor(hex)}
                  style={{ backgroundColor: hex }}
                  aria-label={`Select color ${hex}`}
                  className={cn(
                    'h-7 w-7 cursor-pointer rounded-full transition',
                    avatarColor === hex && 'ring-2 ring-slate-900 ring-offset-2'
                  )}
                />
              ))}
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <Button type="submit" loading={mutation.isPending}>
              Save Profile
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
