import { apiUrl } from './api'

type ManagedRole = 'ciudadano' | 'funcionario' | 'cuadrilla'
export type AccountStatus = 'activo' | 'inactivo'
export type Account = {
  id: string
  nombre: string
  correo: string
  rol: ManagedRole
  estado: AccountStatus
  fecha_registro: string
}

export type AccountDetails = Pick<Account, 'nombre' | 'correo'>
export type AccountCreation = AccountDetails & {
  rol: Exclude<ManagedRole, 'ciudadano'>
  contrasena: string
}

const accountsPath = '/api/v1/administracion/cuentas'
export const accountsPageSize = 50

export class AccountsRequestError extends Error {
  status: number

  constructor(status: number) {
    super('accounts_request')
    this.status = status
  }
}

function parseAccount(data: unknown): Account {
  const account = data as Partial<Account> | null
  if (!account || typeof account.id !== 'string' || typeof account.nombre !== 'string' ||
    typeof account.correo !== 'string' || typeof account.fecha_registro !== 'string' ||
    !Number.isFinite(Date.parse(account.fecha_registro)) ||
    (account.rol !== 'ciudadano' && account.rol !== 'funcionario' && account.rol !== 'cuadrilla') ||
    (account.estado !== 'activo' && account.estado !== 'inactivo')) {
    throw new Error('invalid_account')
  }
  return {
    id: account.id,
    nombre: account.nombre,
    correo: account.correo,
    rol: account.rol,
    estado: account.estado,
    fecha_registro: account.fecha_registro,
  }
}

async function accountRequest(
  path: string,
  method: 'GET' | 'POST' | 'PATCH',
  body?: AccountCreation | AccountDetails | { estado: AccountStatus },
  controller = new AbortController(),
): Promise<unknown> {
  const headers = new Headers({ 'X-SGIP-Canal': 'web' })
  if (body) headers.set('Content-Type', 'application/json')
  const timeout = window.setTimeout(() => controller.abort(), 15000)
  try {
    const response = await fetch(apiUrl(path), {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
      credentials: 'include',
      cache: 'no-store',
      redirect: 'error',
      signal: controller.signal,
    })
    if (response.status !== (method === 'POST' ? 201 : 200)) {
      throw new AccountsRequestError(response.status)
    }
    return await response.json()
  } finally {
    window.clearTimeout(timeout)
  }
}

export async function listAccounts(offset: number, controller: AbortController) {
  const result = await accountRequest(
    `${accountsPath}?limite=${accountsPageSize}&desplazamiento=${offset}`, 'GET', undefined, controller,
  ) as { cuentas?: unknown; hay_mas?: unknown } | null
  if (!result || !Array.isArray(result.cuentas) || typeof result.hay_mas !== 'boolean') {
    throw new Error('invalid_accounts')
  }
  return { cuentas: result.cuentas.map(parseAccount), hay_mas: result.hay_mas }
}

export async function createAccount(input: AccountCreation) {
  return parseAccount(await accountRequest(accountsPath, 'POST', input))
}

export async function editAccount(id: string, input: AccountDetails) {
  return parseAccount(await accountRequest(`${accountsPath}/${encodeURIComponent(id)}`, 'PATCH', input))
}

export async function changeAccountStatus(id: string, estado: AccountStatus) {
  return parseAccount(await accountRequest(`${accountsPath}/${encodeURIComponent(id)}/estado`, 'PATCH', { estado }))
}
