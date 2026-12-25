import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'

import { LoadingState, PermissionState } from './States'
import { useAuth } from '../context/AuthContext'

export function RouteGuard({
  children,
  requireApprover = false,
}: {
  children: ReactNode
  requireApprover?: boolean
}) {
  const { user, restoring, isApprover } = useAuth()
  const location = useLocation()

  if (restoring) return <LoadingState label="Restoring your session..." />
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  if (requireApprover && !isApprover) {
    return (
      <PermissionState message="Only approver or admin roles can review the approval queue." />
    )
  }
  return children
}
