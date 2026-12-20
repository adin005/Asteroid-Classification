import { Routes } from '@angular/router';
import { authGuard } from './core/auth.guard';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'catalog' },
  { path: 'catalog', loadComponent: () => import('./features/catalog/catalog-list').then((m) => m.CatalogList), title: 'Catalogue' },
  { path: 'catalog/:id', loadComponent: () => import('./features/catalog/asteroid-detail').then((m) => m.AsteroidDetail), title: 'Asteroid' },
  { path: 'predict', canActivate: [authGuard], loadComponent: () => import('./features/predict/predict').then((m) => m.Predict), title: 'Triage' },
  { path: 'history', canActivate: [authGuard], loadComponent: () => import('./features/history/history').then((m) => m.History), title: 'History' },
  { path: 'login', loadComponent: () => import('./features/auth/login').then((m) => m.Login), title: 'Sign in' },
  { path: 'register', loadComponent: () => import('./features/auth/register').then((m) => m.Register), title: 'Register' },
  { path: '**', redirectTo: 'catalog' },
];
