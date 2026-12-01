import { Component, OnInit, computed, inject, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AppointmentService, Doctor, Slot } from '../../services/appointment.service';
import { Pet, PetService } from '../../services/pet.service';
import { AppUser, UserService } from '../../services/user.service';

interface TutorForm {
  full_name: string;
  email: string;
  phone: string;
  password: string;
}
interface PetForm {
  name: string;
  species: string;
  breed: string;
  birth_year: number | null;
}

/**
 * Recepción: registro de tutores y mascotas (CRUD) y reserva a nombre del tutor
 * (atención presencial o telefónica).
 */
@Component({
  selector: 'app-tutors-panel',
  standalone: true,
  imports: [FormsModule],
  template: `
    <section class="card">
      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 class="text-2xl">Tutores y mascotas</h2>
          <p class="text-sm">Registra tutores, sus mascotas y reserva horas a su nombre.</p>
        </div>
        <div class="flex gap-2">
          <input [ngModel]="search()" (ngModelChange)="search.set($event)" (keyup.enter)="loadTutors()"
                 placeholder="Buscar por nombre o correo" class="input w-64 py-2.5" aria-label="Buscar tutor" />
          <button type="button" (click)="loadTutors()" class="btn-dark">Buscar</button>
        </div>
      </div>

      @if (msg(); as m) {
        <p role="alert" class="mt-4" [class]="m.ok ? 'alert-success' : 'alert-error'">{{ m.text }}</p>
      }

      <div class="mt-6 grid gap-6 lg:grid-cols-[320px_1fr]">
        <!-- Lista y formulario de tutor -->
        <div class="space-y-4">
          <ul class="max-h-72 space-y-2 overflow-y-auto pr-1">
            @for (t of tutors(); track t.id) {
              <li>
                <button type="button" (click)="selectTutor(t)"
                        class="w-full rounded-2xl px-4 py-3 text-left transition"
                        [class]="selected()?.id === t.id ? 'bg-espresso text-cream' : 'bg-cream hover:bg-cream-deep'">
                  <p class="font-medium" [class]="selected()?.id === t.id ? 'text-cream' : 'text-espresso'">{{ t.full_name }}</p>
                  <p class="text-xs" [class]="selected()?.id === t.id ? 'text-cream/80' : ''">
                    {{ t.email }} · {{ t.pets_count }} mascota(s) · {{ t.appointments_count }} cita(s)
                  </p>
                </button>
              </li>
            } @empty {
              <li class="rounded-2xl bg-cream px-4 py-3 text-sm">No se encontraron tutores.</li>
            }
          </ul>

          <form (ngSubmit)="saveTutor()" class="space-y-3 rounded-2xl border border-line p-4">
            <p class="font-medium text-espresso">{{ editingTutorId() ? 'Editar tutor' : 'Registrar tutor' }}</p>
            <input name="tName" [(ngModel)]="tutorForm.full_name" placeholder="Nombre completo" class="input py-2.5" />
            <input name="tEmail" type="email" [(ngModel)]="tutorForm.email" placeholder="Correo electrónico" class="input py-2.5" />
            <input name="tPhone" [(ngModel)]="tutorForm.phone" placeholder="Teléfono" class="input py-2.5" />
            <input name="tPass" type="password" [(ngModel)]="tutorForm.password" autocomplete="new-password"
                   [placeholder]="editingTutorId() ? 'Nueva contraseña (opcional)' : 'Contraseña inicial (mín. 6)'" class="input py-2.5" />
            <div class="flex gap-2">
              <button type="submit" class="btn-primary flex-1 py-2.5">{{ editingTutorId() ? 'Guardar cambios' : 'Registrar' }}</button>
              @if (editingTutorId()) {
                <button type="button" (click)="resetTutorForm()" class="btn-ghost py-2.5">Cancelar</button>
              }
            </div>
          </form>
        </div>

        <!-- Detalle del tutor seleccionado -->
        @if (selected(); as t) {
          <div class="space-y-6">
            <div class="flex flex-wrap items-start justify-between gap-3 rounded-2xl bg-cream p-5">
              <div>
                <p class="text-xl text-espresso">{{ t.full_name }}</p>
                <p class="text-sm">{{ t.email }} · {{ t.phone || 'sin teléfono' }}</p>
              </div>
              <div class="flex gap-4">
                <button type="button" (click)="editTutor(t)" class="btn-link text-coral">Editar</button>
                <button type="button" (click)="deleteTutor(t)" class="btn-link text-muted">Eliminar</button>
              </div>
            </div>

            <div class="grid gap-6 md:grid-cols-2">
              <!-- Mascotas -->
              <div>
                <h3 class="mb-3 text-lg">Mascotas</h3>
                <ul class="mb-3 space-y-2">
                  @for (p of pets(); track p.id) {
                    <li class="flex items-center justify-between gap-2 rounded-xl border border-line px-4 py-2.5">
                      <span>
                        <span class="font-medium text-espresso">{{ p.name }}</span>
                        <span class="text-xs"> · {{ p.species }}{{ p.breed ? ' · ' + p.breed : '' }}{{ p.birth_year ? ' · ' + p.birth_year : '' }}</span>
                      </span>
                      <span class="flex gap-3">
                        <button type="button" (click)="editPet(p)" class="btn-link text-coral">Editar</button>
                        <button type="button" (click)="deletePet(p)" class="btn-link text-muted">Eliminar</button>
                      </span>
                    </li>
                  } @empty {
                    <li class="text-sm">Sin mascotas registradas.</li>
                  }
                </ul>
                <form (ngSubmit)="savePet()" class="space-y-2">
                  <input name="pName" [(ngModel)]="petForm.name" placeholder="Nombre de la mascota" class="input py-2.5" />
                  <div class="grid grid-cols-2 gap-2">
                    <select name="pSpecies" [(ngModel)]="petForm.species" class="input py-2.5">
                      <option value="Canino">Canino</option>
                      <option value="Felino">Felino</option>
                      <option value="Otro">Otro</option>
                    </select>
                    <input name="pYear" type="number" min="1990" [(ngModel)]="petForm.birth_year" placeholder="Año nac." class="input py-2.5" />
                  </div>
                  <input name="pBreed" [(ngModel)]="petForm.breed" placeholder="Raza (opcional)" class="input py-2.5" />
                  <div class="flex gap-2">
                    <button type="submit" class="btn-dark flex-1 py-2">{{ editingPetId() ? 'Guardar mascota' : 'Agregar mascota' }}</button>
                    @if (editingPetId()) {
                      <button type="button" (click)="resetPetForm()" class="btn-ghost py-2">Cancelar</button>
                    }
                  </div>
                </form>
              </div>

              <!-- Reserva a nombre del tutor -->
              <div>
                <h3 class="mb-3 text-lg">Reservar hora</h3>
                <div class="space-y-2">
                  <select [ngModel]="bookPetId()" (ngModelChange)="bookPetId.set($event)" class="input py-2.5" aria-label="Mascota">
                    <option [ngValue]="null" disabled>Mascota</option>
                    @for (p of pets(); track p.id) { <option [ngValue]="p.id">{{ p.name }}</option> }
                  </select>
                  <select [ngModel]="bookDoctorId()" (ngModelChange)="bookDoctorId.set($event); loadSlots()" class="input py-2.5" aria-label="Médico">
                    <option [ngValue]="null" disabled>Médico</option>
                    @for (d of activeDoctors(); track d.id) { <option [ngValue]="d.id">{{ d.full_name }} (box {{ d.box_number }})</option> }
                  </select>
                  <input type="date" [min]="today" [ngModel]="bookDate()" (ngModelChange)="bookDate.set($event); loadSlots()" class="input py-2.5" aria-label="Fecha" />
                  <div class="flex flex-wrap gap-2 pt-1">
                    @for (s of slots(); track s.start_time) {
                      <button type="button" (click)="bookSlot.set(s)"
                              class="rounded-full border px-3 py-1.5 text-sm"
                              [class]="bookSlot()?.start_time === s.start_time ? 'border-espresso bg-espresso text-cream' : 'border-line hover:border-coral'">
                        {{ s.start_time.substring(11, 16) }}
                      </button>
                    } @empty {
                      @if (bookDoctorId()) { <p class="text-sm">Sin bloques libres ese día.</p> }
                    }
                  </div>
                  <button type="button" (click)="book()" [disabled]="!bookSlot() || !bookPetId()" class="btn-primary mt-2 w-full py-2.5">
                    Reservar para {{ t.full_name }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        } @else {
          <p class="rounded-2xl bg-cream px-5 py-10 text-center">Selecciona un tutor o registra uno nuevo.</p>
        }
      </div>
    </section>
  `,
})
export class TutorsPanelComponent implements OnInit {
  private usersApi = inject(UserService);
  private petsApi = inject(PetService);
  private appts = inject(AppointmentService);

  /** Avisa a la agenda que se creó una cita. */
  booked = output<void>();

  readonly today = new Date().toLocaleDateString('en-CA');
  search = signal('');
  tutors = signal<AppUser[]>([]);
  selected = signal<AppUser | null>(null);
  pets = signal<Pet[]>([]);
  msg = signal<{ ok: boolean; text: string } | null>(null);

  editingTutorId = signal<number | null>(null);
  tutorForm: TutorForm = this.emptyTutor();
  editingPetId = signal<number | null>(null);
  petForm: PetForm = this.emptyPet();

  doctors = signal<Doctor[]>([]);
  activeDoctors = computed(() => this.doctors().filter((d) => d.is_active));
  bookPetId = signal<number | null>(null);
  bookDoctorId = signal<number | null>(null);
  bookDate = signal(this.today);
  slots = signal<Slot[]>([]);
  bookSlot = signal<Slot | null>(null);

  ngOnInit(): void {
    this.loadTutors();
    this.appts.getDoctors().subscribe((list) => this.doctors.set(list));
  }

  private emptyTutor(): TutorForm {
    return { full_name: '', email: '', phone: '', password: '' };
  }

  private emptyPet(): PetForm {
    return { name: '', species: 'Canino', breed: '', birth_year: null };
  }

  private notify(ok: boolean, text: unknown): void {
    const message = typeof text === 'string' ? text : 'Revisa los datos e intenta de nuevo.';
    this.msg.set({ ok, text: message });
    setTimeout(() => this.msg()?.text === message && this.msg.set(null), 5000);
  }

  private errorText(err: { error?: { detail?: unknown } }): unknown {
    const d = err.error?.detail;
    return Array.isArray(d) ? 'Revisa los campos: ' + d.map((x: { loc?: string[] }) => x.loc?.at(-1)).join(', ') : d;
  }

  loadTutors(selectId?: number): void {
    this.usersApi.list({ q: this.search().trim() || undefined }).subscribe({
      next: (list) => {
        this.tutors.set(list);
        const keep = list.find((t) => t.id === (selectId ?? this.selected()?.id));
        if (keep) this.selectTutor(keep);
        else if (this.selected() && !keep) this.selected.set(null);
      },
      error: (err) => this.notify(false, this.errorText(err)),
    });
  }

  selectTutor(t: AppUser): void {
    this.selected.set(t);
    this.resetPetForm();
    this.petsApi.list(t.id).subscribe((list) => {
      this.pets.set(list);
      if (!list.some((p) => p.id === this.bookPetId())) this.bookPetId.set(list[0]?.id ?? null);
    });
  }

  editTutor(t: AppUser): void {
    this.editingTutorId.set(t.id);
    this.tutorForm = { full_name: t.full_name, email: t.email, phone: t.phone ?? '', password: '' };
  }

  resetTutorForm(): void {
    this.editingTutorId.set(null);
    this.tutorForm = this.emptyTutor();
  }

  saveTutor(): void {
    const f = this.tutorForm;
    const id = this.editingTutorId();
    if (f.full_name.trim().length < 3 || !f.email.includes('@') || (!id && f.password.length < 6)) {
      this.notify(false, 'Completa nombre (mín. 3), correo válido y contraseña (mín. 6).');
      return;
    }
    const data = { full_name: f.full_name.trim(), email: f.email.trim(), phone: f.phone.trim(), ...(f.password ? { password: f.password } : {}) };
    (id ? this.usersApi.update(id, data) : this.usersApi.create({ ...data, role: 'TUTOR' })).subscribe({
      next: (u) => {
        this.notify(true, id ? 'Tutor actualizado.' : `Tutor ${u.full_name} registrado.`);
        this.resetTutorForm();
        this.loadTutors(u.id);
      },
      error: (err) => this.notify(false, this.errorText(err)),
    });
  }

  deleteTutor(t: AppUser): void {
    if (!confirm(`¿Eliminar a ${t.full_name} y sus mascotas? Esta acción no se puede deshacer.`)) return;
    this.usersApi.delete(t.id).subscribe({
      next: () => {
        this.notify(true, `${t.full_name} fue eliminado.`);
        this.selected.set(null);
        this.loadTutors();
      },
      error: (err) => this.notify(false, this.errorText(err)),
    });
  }

  editPet(p: Pet): void {
    this.editingPetId.set(p.id);
    this.petForm = { name: p.name, species: p.species, breed: p.breed ?? '', birth_year: p.birth_year };
  }

  resetPetForm(): void {
    this.editingPetId.set(null);
    this.petForm = this.emptyPet();
  }

  savePet(): void {
    const t = this.selected();
    if (!t || !this.petForm.name.trim()) {
      this.notify(false, 'Ingresa el nombre de la mascota.');
      return;
    }
    const data = { ...this.petForm, name: this.petForm.name.trim(), breed: this.petForm.breed.trim() || null };
    const id = this.editingPetId();
    (id ? this.petsApi.update(id, data) : this.petsApi.create({ ...data, tutor_id: t.id })).subscribe({
      next: (p) => {
        this.notify(true, id ? 'Mascota actualizada.' : `${p.name} agregada.`);
        this.loadTutors(t.id);
      },
      error: (err) => this.notify(false, this.errorText(err)),
    });
  }

  deletePet(p: Pet): void {
    if (!confirm(`¿Eliminar a ${p.name}?`)) return;
    this.petsApi.delete(p.id).subscribe({
      next: () => {
        this.notify(true, `${p.name} fue eliminada.`);
        this.loadTutors(p.tutor_id);
      },
      error: (err) => this.notify(false, this.errorText(err)),
    });
  }

  loadSlots(): void {
    this.bookSlot.set(null);
    const id = this.bookDoctorId();
    if (!id || !this.bookDate()) return;
    this.appts.getAvailableSlots(id, this.bookDate()).subscribe((s) => this.slots.set(s));
  }

  book(): void {
    const t = this.selected();
    const slot = this.bookSlot();
    const doctor = this.bookDoctorId();
    if (!t || !slot || !doctor) return;
    this.appts.reserve(doctor, slot, this.bookPetId(), t.id).subscribe({
      next: () => {
        this.notify(true, `Hora reservada para ${t.full_name} el ${this.bookDate()} a las ${slot.start_time.substring(11, 16)}.`);
        this.loadSlots();
        this.loadTutors(t.id);
        this.booked.emit();
      },
      error: (err) => {
        this.notify(false, err.status === 409 ? 'Ese bloque acaba de ser tomado. Elige otro.' : this.errorText(err));
        this.loadSlots();
      },
    });
  }
}
