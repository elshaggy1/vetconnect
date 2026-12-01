import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from '../api.config';

export interface Pet {
  id: number;
  tutor_id: number;
  tutor_name: string;
  name: string;
  species: string;
  breed: string | null;
  birth_year: number | null;
}

export interface PetInput {
  name: string;
  species: string;
  breed?: string | null;
  birth_year?: number | null;
  tutor_id?: number; // solo recepción/admin
}

@Injectable({ providedIn: 'root' })
export class PetService {
  private http = inject(HttpClient);

  list(tutorId?: number): Observable<Pet[]> {
    const params = tutorId ? new HttpParams().set('tutor_id', tutorId) : undefined;
    return this.http.get<Pet[]>(`${API_URL}/pets`, { params });
  }

  create(data: PetInput): Observable<Pet> {
    return this.http.post<Pet>(`${API_URL}/pets`, data);
  }

  update(id: number, data: Partial<PetInput>): Observable<Pet> {
    return this.http.put<Pet>(`${API_URL}/pets/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/pets/${id}`);
  }
}
