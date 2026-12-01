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

@Injectable({ providedIn: 'root' })
export class UserService {
  private http = inject(HttpClient);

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
