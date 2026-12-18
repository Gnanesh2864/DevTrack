import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { workspacesApi } from '../services/endpoints';
import { useAuth } from './AuthContext';
import type { Workspace } from '../types';

const STORAGE_KEY = 'devtrack_active_workspace';

interface WorkspaceContextValue {
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  activeWorkspaceId: string | null;
  setActiveWorkspaceId: (id: string) => void;
  isLoading: boolean;
  refetchWorkspaces: () => Promise<unknown>;
  canManageWorkspace: boolean;
  isOwner: boolean;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuth();
  const [selectedId, setSelectedId] = useState<string | null>(() => {
    try {
      return typeof window !== 'undefined' ? window.localStorage?.getItem(STORAGE_KEY) ?? null : null;
    } catch {
      return null;
    }
  });

  const {
    data: workspacesData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ['workspaces'],
    queryFn: workspacesApi.list,
    enabled: isAuthenticated,
    staleTime: 30_000,
  });

  const workspaces = useMemo(() => workspacesData ?? [], [workspacesData]);

  useEffect(() => {
    if (!workspaces.length) return;
    const stillExists = selectedId && workspaces.some((w) => w.id === selectedId);
    if (!stillExists) {
      const firstId = workspaces[0].id;
      setSelectedId(firstId);
      try {
        window.localStorage?.setItem(STORAGE_KEY, firstId);
      } catch {
        // Ignore storage restrictions
      }
    }
  }, [workspaces, selectedId]);

  const setActiveWorkspaceId = useCallback((id: string) => {
    setSelectedId(id);
    try {
      window.localStorage?.setItem(STORAGE_KEY, id);
    } catch {
      // Ignore storage restrictions
    }
  }, []);

  const activeWorkspace = useMemo(
    () => workspaces.find((w) => w.id === selectedId) ?? workspaces[0] ?? null,
    [workspaces, selectedId]
  );

  const canManageWorkspace =
    activeWorkspace?.current_user_role === 'owner' ||
    activeWorkspace?.current_user_role === 'admin';
  const isOwner = activeWorkspace?.current_user_role === 'owner';

  return (
    <WorkspaceContext.Provider
      value={{
        workspaces,
        activeWorkspace,
        activeWorkspaceId: activeWorkspace?.id ?? null,
        setActiveWorkspaceId,
        isLoading: isAuthenticated && isLoading,
        refetchWorkspaces: refetch,
        canManageWorkspace,
        isOwner,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error('useWorkspace must be used within WorkspaceProvider');
  return ctx;
}
