import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from '../api.config';

export type ManagedRole = 'TUTOR' | 'RECEPCIONISTA' | 'ADMIN';

export interface AppUser {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  role: ManagedRole;
  pets_count: number;
  appointments_count: number;
}

export interface UserInput {
  full_name: string;
  email: string;
  password?: string;
  phone?: string;
  role?: ManagedRole;
}

export interface Profile {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  role: string;
  access_token: string | null;
}

export interface ProfileInput {
  full_name?: string;
  email?: string;
  phone?: string;
  current_password?: string;
  new_password?: string;
}

/** Texto de confirmación: un tutor se elimina junto con sus mascotas, citas y fichas clínicas. */
export function deleteWarning(u: AppUser): string {
  const extra =
    u.role === 'TUTOR' && (u.pets_count || u.appointments_count)
      ? `

También se eliminarán sus ${u.pets_count} mascota(s) y ${u.appointments_count} cita(s), incluido su historial clínico.`
      : '';
  return `¿Eliminar la cuenta de ${u.full_name}?${extra}

Esta acción no se puede deshacer.`;
}

@Injectable({ providedIn: 'root' })
export class UserService {
  private http = inject(HttpClient);

  getMe(): Observable<Profile> {
    return this.http.get<Profile>(`${API_URL}/users/me`);
  }

  updateMe(data: ProfileInput): Observable<Profile> {
    return this.http.put<Profile>(`${API_URL}/users/me`, data);
  }

  list(filters: { role?: ManagedRole | null; q?: string } = {}): Observable<AppUser[]> {
    let params = new HttpParams();
    if (filters.role) params = params.set('role', filters.role);
    if (filters.q) params = params.set('q', filters.q);
    return this.http.get<AppUser[]>(`${API_URL}/users`, { params });
  }

  create(data: UserInput): Observable<AppUser> {
    return this.http.post<AppUser>(`${API_URL}/users`, data);
  }

  update(id: number, data: Partial<UserInput>): Observable<AppUser> {
    return this.http.put<AppUser>(`${API_URL}/users/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/users/${id}`);
  }
}
