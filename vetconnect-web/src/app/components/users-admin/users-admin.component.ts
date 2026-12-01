import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '../../services/auth.service';
import { AppUser, ManagedRole, UserService } from '../../services/user.service';

const ROLE_LABEL: Record<ManagedRole, string> = { TUTOR: 'Tutor', RECEPCIONISTA: 'Recepción', ADMIN: 'Administrador' };

/** Administración: CRUD de tutores, recepcionistas y administradores. */
@Component({
  selector: 'app-users-admin',
  standalone: true,
  imports: [FormsModule],
  template: `
    <section class="card">
      <div class="flex flex-wrap items-end justify-between gap-4">
        <h2 class="text-2xl">Usuarios</h2>
        <div class="flex flex-wrap gap-2">
          <select [ngModel]="roleFilter()" (ngModelChange)="roleFilter.set($event); load()" class="input w-44 py-2.5" aria-label="Filtrar por rol">
            <option [ngValue]="null">Todos los roles</option>
            @for (r of roles; track r) { <option [ngValue]="r">{{ roleLabel[r] }}</option> }
          </select>
          <input [ngModel]="q()" (ngModelChange)="q.set($event)" (keyup.enter)="load()" placeholder="Buscar" class="input w-48 py-2.5" aria-label="Buscar usuario" />
          <button type="button" (click)="load()" class="btn-dark">Buscar</button>
        </div>
      </div>

      @if (msg(); as m) {
        <p role="alert" class="mt-4" [class]="m.ok ? 'alert-success' : 'alert-error'">{{ m.text }}</p>
      }

      <div class="mt-4 overflow-x-auto">
        <table class="table">
          <thead>
            <tr><th>Nombre</th><th>Correo</th><th>Teléfono</th><th>Rol</th><th>Mascotas</th><th>Citas</th><th class="text-right">Acciones</th></tr>
          </thead>
          <tbody>
            @for (u of users(); track u.id) {
              <tr [class]="editingId() === u.id ? 'bg-coral-soft/40' : ''">
                <td class="text-espresso">{{ u.full_name }}</td>
                <td>{{ u.email }}</td>
                <td>{{ u.phone || '-' }}</td>
                <td><span class="badge-confirmed">{{ roleLabel[u.role] }}</span></td>
                <td>{{ u.pets_count }}</td>
                <td>{{ u.appointments_count }}</td>
                <td class="whitespace-nowrap text-right">
                  <button (click)="edit(u)" class="btn-link text-coral">Editar</button>
                  @if (u.email !== myEmail) {
                    <button (click)="remove(u)" class="btn-link ml-3 text-muted">Eliminar</button>
                  }
                </td>
              </tr>
            } @empty {
              <tr><td colspan="7" class="text-center">Sin resultados.</td></tr>
            }
          </tbody>
        </table>
      </div>

      <form (ngSubmit)="save()" class="mt-6 grid gap-4 border-t border-line pt-6 sm:grid-cols-2 lg:grid-cols-3">
        <p class="text-lg text-espresso sm:col-span-2 lg:col-span-3">{{ editingId() ? 'Editar usuario' : 'Crear usuario' }}</p>
        <div><label class="label" for="uName">Nombre completo</label><input id="uName" name="uName" [(ngModel)]="form.full_name" class="input" /></div>
        <div><label class="label" for="uEmail">Correo</label><input id="uEmail" name="uEmail" type="email" [(ngModel)]="form.email" class="input" /></div>
        <div><label class="label" for="uPhone">Teléfono</label><input id="uPhone" name="uPhone" [(ngModel)]="form.phone" class="input" /></div>
        <div>
          <label class="label" for="uRole">Rol</label>
          <select id="uRole" name="uRole" [(ngModel)]="form.role" [disabled]="!!editingId()" class="input">
            @for (r of roles; track r) { <option [ngValue]="r">{{ roleLabel[r] }}</option> }
          </select>
        </div>
        <div>
          <label class="label" for="uPass">Contraseña {{ editingId() ? '(opcional)' : '' }}</label>
          <input id="uPass" name="uPass" type="password" autocomplete="new-password" [(ngModel)]="form.password" class="input" />
        </div>
        <div class="flex items-end gap-2">
          <button type="submit" class="btn-primary flex-1 py-3">{{ editingId() ? 'Guardar cambios' : 'Crear usuario' }}</button>
          @if (editingId()) { <button type="button" (click)="reset()" class="btn-ghost py-3">Cancelar</button> }
        </div>
      </form>
    </section>
  `,
})
export class UsersAdminComponent implements OnInit {
  private api = inject(UserService);
  readonly myEmail = inject(AuthService).getEmail();
  readonly roles: ManagedRole[] = ['TUTOR', 'RECEPCIONISTA', 'ADMIN'];
  readonly roleLabel = ROLE_LABEL;

  users = signal<AppUser[]>([]);
  roleFilter = signal<ManagedRole | null>(null);
  q = signal('');
  editingId = signal<number | null>(null);
  msg = signal<{ ok: boolean; text: string } | null>(null);
  form = this.empty();

  ngOnInit(): void {
    this.load();
  }

  private empty() {
    return { full_name: '', email: '', phone: '', password: '', role: 'TUTOR' as ManagedRole };
  }

  private notify(ok: boolean, text: unknown): void {
    const message = typeof text === 'string' ? text : 'Revisa los datos e intenta de nuevo.';
    this.msg.set({ ok, text: message });
    setTimeout(() => this.msg()?.text === message && this.msg.set(null), 5000);
  }

  load(): void {
    this.api.list({ role: this.roleFilter(), q: this.q().trim() || undefined }).subscribe({
      next: (list) => this.users.set(list),
      error: (err) => this.notify(false, err.error?.detail),
    });
  }

  edit(u: AppUser): void {
    this.editingId.set(u.id);
    this.form = { full_name: u.full_name, email: u.email, phone: u.phone ?? '', password: '', role: u.role };
  }

  reset(): void {
    this.editingId.set(null);
    this.form = this.empty();
  }

  save(): void {
    const f = this.form;
    const id = this.editingId();
    if (f.full_name.trim().length < 3 || !f.email.includes('@') || (!id && f.password.length < 6)) {
      this.notify(false, 'Completa nombre (mín. 3), correo válido y contraseña (mín. 6).');
      return;
    }
    const base = { full_name: f.full_name.trim(), email: f.email.trim(), phone: f.phone.trim(), ...(f.password ? { password: f.password } : {}) };
    (id ? this.api.update(id, base) : this.api.create({ ...base, role: f.role })).subscribe({
      next: (u) => {
        this.notify(true, id ? 'Usuario actualizado.' : `Usuario ${u.full_name} creado.`);
        this.reset();
        this.load();
      },
      error: (err) => this.notify(false, err.error?.detail),
    });
  }

  remove(u: AppUser): void {
    if (!confirm(`¿Eliminar a ${u.full_name}? Esta acción no se puede deshacer.`)) return;
    this.api.delete(u.id).subscribe({
      next: () => {
        this.notify(true, `${u.full_name} fue eliminado.`);
        if (this.editingId() === u.id) this.reset();
        this.load();
      },
      error: (err) => this.notify(false, err.error?.detail),
    });
  }
}
