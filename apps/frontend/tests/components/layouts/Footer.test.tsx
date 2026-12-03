import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import Footer from '@/components/layouts/Footer';

vi.mock('next/link', () => ({
  default: ({ children, href, ...rest }: { children: React.ReactNode; href: string }) =>
    <a href={href} {...rest}>{children}</a>,
}));

describe('Footer', () => {
  it('renders the employer navigation, legal links and a copyright line', () => {
    render(<Footer audience="employer" />);
    const postings = screen.getByText('Postings').closest('a') as HTMLAnchorElement;
    expect(postings.getAttribute('href')).toBe('/employer/jobs');
    expect(screen.getByText('Privacy')).toBeTruthy();
    expect(screen.getByText(/©/)).toBeTruthy();
  });

  it('shows candidates only the legal column — no job-board links', () => {
    render(<Footer />);
    expect(screen.getByText('Privacy')).toBeTruthy();
    expect(screen.queryByText('Job feed')).toBeNull();
    expect(screen.queryByText('Postings')).toBeNull();
  });
});
