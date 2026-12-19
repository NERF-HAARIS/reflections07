import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
}

interface AuthState {
  token: string | null;
  user: AuthUser | null;
  activeWorkspaceId: string | null;
  setSession: (token: string, user: AuthUser) => void;
  setActiveWorkspaceId: (workspaceId: string | null) => void;
  clearSession: () => void;
}

function setSessionCookie(enabled: boolean) {
  if (typeof document === "undefined") return;
  if (enabled) {
    document.cookie = "reflections_session=1; Path=/; SameSite=Lax";
  } else {
    document.cookie = "reflections_session=; Path=/; Max-Age=0; SameSite=Lax";
  }
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      activeWorkspaceId: null,
      setSession: (token, user) => {
        setSessionCookie(true);
        set({ token, user });
      },
      setActiveWorkspaceId: (activeWorkspaceId) => set({ activeWorkspaceId }),
      clearSession: () => {
        setSessionCookie(false);
        set({ token: null, user: null, activeWorkspaceId: null });
      },
    }),
    {
      name: "reflections_auth",
      partialize: (state) => ({
        token: state.token,
        user: state.user,
        activeWorkspaceId: state.activeWorkspaceId,
      }),
    }
  )
);
