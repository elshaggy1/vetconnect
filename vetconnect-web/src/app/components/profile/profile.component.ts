import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../services/auth.service';
import { ProfileInput, UserService } from '../../services/user.service';
import { TopbarComponent } from '../topbar/topbar.component';

/** "Mi cuenta": el tutor edita sus datos. Cambiar correo o contraseña pide la contraseña actual. */
@Component({
  selector: 'app-profile',
  standalone: true,
  imports: [FormsModule, RouterLink, TopbarComponent],
  template: `
    <app-topbar />

    <main class="page">
      <section class="relative overflow-hidden rounded-4xl bg-espresso px-8 py-12 sm:px-12">
        <p class="eyebrow">Mi cuenta</p>
        <h1 class="max-w-2xl text-4xl leading-tight text-cream sm:text-5xl">Tus <span class="text-coral">datos</span> de contacto</h1>
        <p class="mt-4 max-w-xl text-cream/80">La clínica usa este correo y teléfono para confirmar y recordarte las citas.</p>
        <div class="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-coral/15" aria-hidden="true"></div>
      </section>

      <form (ngSubmit)="save()" class="card mt-6 grid max-w-3xl gap-5 sm:grid-cols-2">
        <div class="sm:col-span-2">
          <label class="label" for="pName">Nombre completo</label>
          <input id="pName" name="pName" [(ngModel)]="form.full_name" autocomplete="name" class="input" />
        </div>
        <div>
          <label class="label" for="pEmail">Correo electrónico</label>
          <input id="pEmail" name="pEmail" type="email" [(ngModel)]="form.email" autocomplete="email" class="input" />
        </div>
        <div>
          <label class="label" for="pPhone">Teléfono</label>
          <input id="pPhone" name="pPhone" type="tel" [(ngModel)]="form.phone" autocomplete="tel" placeholder="+56 9 1234 5678" class="input" />
        </div>

        <div class="border-t border-line pt-5 sm:col-span-2">
          <p class="text-lg text-espresso">Cambiar contraseña <span class="text-sm text-muted">(opcional)</span></p>
        </div>
        <div>
          <label class="label" for="pNew">Nueva contraseña</label>
          <input id="pNew" name="pNew" type="password" [(ngModel)]="form.new_password" autocomplete="new-password" class="input" />
        </div>
        <div>
          <label class="label" for="pNew2">Repetir nueva contraseña</label>
          <input id="pNew2" name="pNew2" type="password" [(ngModel)]="form.confirm" autocomplete="new-password" class="input" />
        </div>

        @if (needsCurrentPassword()) {
          <div class="sm:col-span-2">
            <label class="label" for="pCurrent">Contraseña actual</label>
            <input id="pCurrent" name="pCurrent" type="password" [(ngModel)]="form.current_password" autocomplete="current-password" class="input sm:max-w-xs" />
            <p class="mt-1 text-sm">Para cambiar el correo o la contraseña confirma tu contraseña actual.</p>
          </div>
        }

        @if (msg(); as m) {
          <p role="alert" class="sm:col-span-2" [class]="m.ok ? 'alert-success' : 'alert-error'">{{ m.text }}</p>
        }

        <div class="flex flex-wrap gap-3 sm:col-span-2">
          <button type="submit" [disabled]="saving()" class="btn-primary px-8 py-3">{{ saving() ? 'Guardando…' : 'Guardar cambios' }}</button>
          <a routerLink="/reservas" class="btn-ghost px-6 py-3">Volver a reservas</a>
        </div>
      </form>
    </main>
  `,
})
export class ProfileComponent implements OnInit {
  private api = inject(UserService);
  private auth = inject(AuthService);

  saving = signal(false);
  msg = signal<{ ok: boolean; text: string } | null>(null);
  private originalEmail = '';
  form = { full_name: '', email: '', phone: '', new_password: '', confirm: '', current_password: '' };

  ngOnInit(): void {
    this.api.getMe().subscribe((me) => {
      this.originalEmail = me.email;
      this.form = { ...this.form, full_name: me.full_name, email: me.email, phone: me.phone ?? '' };
    });
  }

  needsCurrentPassword(): boolean {
    return this.form.email.trim() !== this.originalEmail || !!this.form.new_password;
  }

  save(): void {
    const f = this.form;
    if (f.full_name.trim().length < 3 || !f.email.includes('@')) {
      this.msg.set({ ok: false, text: 'Completa tu nombre (mín. 3 caracteres) y un correo válido.' });
      return;
    }
    if (f.new_password && (f.new_password.length < 6 || f.new_password !== f.confirm)) {
      this.msg.set({ ok: false, text: 'La nueva contraseña debe tener al menos 6 caracteres y coincidir en ambos campos.' });
      return;
    }
    if (this.needsCurrentPassword() && !f.current_password) {
      this.msg.set({ ok: false, text: 'Ingresa tu contraseña actual para confirmar el cambio.' });
      return;
    }

    const data: ProfileInput = { full_name: f.full_name.trim(), email: f.email.trim(), phone: f.phone.trim() };
    if (f.new_password) data.new_password = f.new_password;
    if (this.needsCurrentPassword()) data.current_password = f.current_password;

    this.saving.set(true);
    this.api.updateMe(data).subscribe({
      next: (me) => {
        this.auth.saveSession(me.access_token, me.full_name);
        this.originalEmail = me.email;
        this.form = { full_name: me.full_name, email: me.email, phone: me.phone ?? '', new_password: '', confirm: '', current_password: '' };
        this.saving.set(false);
        this.msg.set({ ok: true, text: 'Tus datos se guardaron correctamente.' });
      },
      error: (err) => {
        this.saving.set(false);
        const detail = err.error?.detail;
        this.msg.set({ ok: false, text: typeof detail === 'string' ? detail : 'No se pudieron guardar los cambios.' });
      },
    });
  }
}
