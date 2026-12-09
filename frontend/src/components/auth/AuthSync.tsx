'use client';

import { useEffect } from 'react';
import { setSessionCookie } from '@/lib/api';
import { useAuthStore } from '@/store/auth';

export function AuthSync() {
  const { accessToken, hasHydrated } = useAuthStore();

  useEffect(() => {
    if (!hasHydrated) return;

    setSessionCookie(accessToken);
  }, [accessToken, hasHydrated]);

  return null;
}
