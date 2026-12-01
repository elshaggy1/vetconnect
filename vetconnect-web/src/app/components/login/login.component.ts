import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <main class="grid min-h-screen bg-cream lg:grid-cols-2">
      <section class="relative m-3 flex flex-col justify-between overflow-hidden rounded-4xl bg-espresso p-6 text-cream sm:p-12 lg:m-4">
        <span class="flex items-center gap-2 text-lg font-semibold text-cream">
          <span class="grid h-8 w-8 place-items-center rounded-full bg-coral text-espresso" aria-hidden="true">
            <svg viewBox="0 0 24 24" class="h-4 w-4" fill="currentColor"><path d="M10 3h4v7h7v4h-7v7h-4v-7H3v-4h7z" /></svg>
          </span>
          <span>VetConnect<span class="text-coral">.</span></span>
        </span>

        <div class="py-6 sm:py-12">
          <h1 class="max-w-md text-4xl leading-[1.15] text-cream sm:text-6xl">
            La salud de tu <span class="text-coral">mascota</span>, sin filas
          </h1>
          <p class="mt-4 max-w-sm text-cream/80 sm:mt-6">
            Mira los horarios libres de cada médico en tiempo real y confirma tu hora al instante.
          </p>
          <ul class="mt-8 hidden space-y-3 text-sm text-cream/90 sm:block">
            <li class="flex items-center gap-3"><span class="h-2 w-2 rounded-full bg-coral"></span>Reserva sin choques de horario</li>
            <li class="flex items-center gap-3"><span class="h-2 w-2 rounded-full bg-coral"></span>Confirmación y recordatorio por correo</li>
            <li class="flex items-center gap-3"><span class="h-2 w-2 rounded-full bg-coral"></span>Ficha clínica y receta digital</li>
          </ul>
        </div>

        <p class="text-sm text-muted-light">Clínica Veterinaria San Francisco · Talca</p>
        <div class="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-coral/15" aria-hidden="true"></div>
      </section>

      <section class="flex items-center justify-center p-6 sm:p-10">
        @if (mode() === 'login') {
          <form [formGroup]="form" (ngSubmit)="submit()" class="w-full max-w-md space-y-5 rounded-4xl bg-white p-8 sm:p-10" novalidate>
            <div>
              <p class="eyebrow">Bienvenido</p>
              <h2 class="text-4xl">Iniciar sesión</h2>
            </div>

            <div>
              <label for="email" class="label">Correo electrónico</label>
              <input id="email" type="email" formControlName="email" autocomplete="username" class="input" />
              @if (form.controls.email.touched && form.controls.email.invalid) {
                <p class="field-error">
                  {{ form.controls.email.hasError('required') ? 'Ingresa tu correo.' : 'Revisa el formato del correo.' }}
                </p>
              }
            </div>

            <div>
              <label for="password" class="label">Contraseña</label>
              <input id="password" type="password" formControlName="password" autocomplete="current-password" class="input" />
              @if (form.controls.password.touched && form.controls.password.invalid) {
                <p class="field-error">
                  {{ form.controls.password.hasError('required') ? 'Ingresa tu contraseña.' : 'Debe tener al menos 6 caracteres.' }}
                </p>
              }
            </div>

            @if (error()) {
              <p role="alert" class="alert-error">{{ error() }}</p>
            }

            <button type="submit" [disabled]="loading()" class="btn-primary w-full py-3.5">
              {{ loading() ? 'Entrando…' : 'Entrar' }}
            </button>

            <p class="text-center text-sm">
              ¿Primera vez en la clínica?
              <button type="button" (click)="switchMode('register')" class="btn-link text-coral">Crea tu cuenta de tutor</button>
            </p>
          </form>
        } @else {
          <form [formGroup]="registerForm" (ngSubmit)="register()" class="w-full max-w-md space-y-4 rounded-4xl bg-white p-8 sm:p-10" novalidate>
            <div>
              <p class="eyebrow">Tutores</p>
              <h2 class="text-4xl">Crear cuenta</h2>
              <p class="mt-2 text-sm">Registra tu cuenta para reservar horas para tus mascotas.</p>
            </div>

            <div>
              <label for="rName" class="label">Nombre completo</label>
              <input id="rName" formControlName="full_name" autocomplete="name" class="input" />
              @if (registerForm.controls.full_name.touched && registerForm.controls.full_name.invalid) {
                <p class="field-error">Ingresa tu nombre (mínimo 3 caracteres).</p>
              }
            </div>

            <div>
              <label for="rEmail" class="label">Correo electrónico</label>
              <input id="rEmail" type="email" formControlName="email" autocomplete="email" class="input" />
              @if (registerForm.controls.email.touched && registerForm.controls.email.invalid) {
                <p class="field-error">Ingresa un correo válido.</p>
              }
            </div>

            <div>
              <label for="rPhone" class="label">Teléfono <span class="text-muted">(opcional)</span></label>
              <input id="rPhone" type="tel" formControlName="phone" autocomplete="tel" placeholder="+56 9 1234 5678" class="input" />
            </div>

            <div class="grid gap-4 sm:grid-cols-2">
              <div>
                <label for="rPass" class="label">Contraseña</label>
                <input id="rPass" type="password" formControlName="password" autocomplete="new-password" class="input" />
              </div>
              <div>
                <label for="rPass2" class="label">Repetir contraseña</label>
                <input id="rPass2" type="password" formControlName="confirm" autocomplete="new-password" class="input" />
              </div>
            </div>
            @if (registerForm.controls.password.touched && registerForm.controls.password.invalid) {
              <p class="field-error">La contraseña debe tener al menos 6 caracteres.</p>
            } @else if (registerForm.controls.confirm.touched && passwordsDiffer()) {
              <p class="field-error">Las contraseñas no coinciden.</p>
            }

            @if (error()) {
              <p role="alert" class="alert-error">{{ error() }}</p>
            }

            <button type="submit" [disabled]="loading()" class="btn-primary w-full py-3.5">
              {{ loading() ? 'Creando cuenta…' : 'Crear cuenta' }}
            </button>

            <p class="text-center text-sm">
              ¿Ya tienes cuenta?
              <button type="button" (click)="switchMode('login')" class="btn-link text-coral">Inicia sesión</button>
            </p>
            <p class="text-center text-xs text-muted">Las cuentas del personal de la clínica las crea administración.</p>
          </form>
        }
      </section>
    </main>
  `,
})
export class LoginComponent {
  private fb = inject(FormBuilder);
  private auth = inject(AuthService);
  private router = inject(Router);

  mode = signal<'login' | 'register'>('login');
  loading = signal(false);
  error = signal('');

  form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(6)]],
  });

  registerForm = this.fb.nonNullable.group({
    full_name: ['', [Validators.required, Validators.minLength(3)]],
    email: ['', [Validators.required, Validators.email]],
    phone: [''],
    password: ['', [Validators.required, Validators.minLength(6)]],
    confirm: ['', Validators.required],
  });

  switchMode(mode: 'login' | 'register'): void {
    this.mode.set(mode);
    this.error.set('');
  }

  passwordsDiffer(): boolean {
    const { password, confirm } = this.registerForm.getRawValue();
    return password !== confirm;
  }

  register(): void {
    if (this.registerForm.invalid || this.passwordsDiffer()) {
      this.registerForm.markAllAsTouched();
      return;
    }
    this.loading.set(true);
    this.error.set('');
    const { full_name, email, phone, password } = this.registerForm.getRawValue();

    this.auth.register({ full_name: full_name.trim(), email: email.trim(), phone: phone.trim(), password }).subscribe({
      next: () => this.router.navigateByUrl(this.auth.homeRoute()),
      error: (err) => {
        this.loading.set(false);
        this.error.set(
          err.status === 400 && typeof err.error?.detail === 'string'
            ? err.error.detail
            : 'No pudimos crear la cuenta. Revisa los datos e intenta de nuevo.',
        );
      },
    });
  }

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.loading.set(true);
    this.error.set('');
    const { email, password } = this.form.getRawValue();

    this.auth.login(email, password).subscribe({
      next: () => this.router.navigateByUrl(this.auth.homeRoute()),
      error: (err) => {
        this.loading.set(false);
        this.error.set(
          err.status === 401 ? 'Correo o contraseña incorrectos.' : 'No pudimos conectar con el servidor. Intenta de nuevo.',
        );
      },
    });
  }
}
