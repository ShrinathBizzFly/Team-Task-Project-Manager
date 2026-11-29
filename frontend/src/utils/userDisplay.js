const ROLE_LABELS = {
  admin: 'Admin',
  manager: 'Manager',
  employee: 'Employee',
};

export function formatRole(role) {
  if (!role) return '';
  return ROLE_LABELS[role] || `${role[0].toUpperCase()}${role.slice(1)}`;
}

export function formatUserIdentity(user) {
  if (!user?.full_name) return '';
  return `${user.full_name} (${formatRole(user.role)})`;
}
