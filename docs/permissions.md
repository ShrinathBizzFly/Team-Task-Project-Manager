# Role permissions

| Capability | Admin | Manager | Employee |
|---|---:|---:|---:|
| Read all users | Yes | Employee directory | No |
| Create/edit/deactivate users | Yes | No | No |
| Read projects | All | Owned projects | Projects tied to assigned tasks |
| Create/update projects | Yes | Own projects | No |
| Delete projects | Yes | No | No |
| Add/remove project members | Yes | Own projects | No |
| Read tasks | All | Own projects | Assigned tasks only |
| Create/edit/delete tasks | Yes | Own projects | No |
| Change task status | Yes | Own projects | Assigned tasks only |
| Read/create/edit/delete teams | All / yes | Own / yes | None |
| Read/update own profile | Yes | Yes | Yes |

These checks are applied in FastAPI dependencies and endpoint handlers. Frontend role routing is an additional navigation guard and is not the security boundary.
