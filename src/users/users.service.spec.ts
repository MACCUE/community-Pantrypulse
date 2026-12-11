import { ConflictException } from '@nestjs/common';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PrismaService } from '../prisma/prisma.service';
import { UserRole } from './dto/create-user.dto';
import { UsersService } from './users.service';

describe('UsersService', () => {
  let service: UsersService;
  let prisma: {
    user: {
      findUnique: ReturnType<typeof vi.fn>;
      create: ReturnType<typeof vi.fn>;
    };
  };

  beforeEach(() => {
    prisma = {
      user: {
        findUnique: vi.fn(),
        create: vi.fn(),
      },
    };
    service = new UsersService(prisma as unknown as PrismaService);
  });

  it('creates a profile without returning credential fields', async () => {
    const profile = {
      id: 'profile-1',
      name: 'Pantry Donor',
      role: UserRole.DONOR,
      location: null,
      createdAt: new Date('2026-12-04T00:00:00.000Z'),
    };
    prisma.user.findUnique.mockResolvedValue(null);
    prisma.user.create.mockResolvedValue(profile);

    const result = await service.create({
      name: 'Pantry Donor',
      email: 'donor@example.invalid',
      role: UserRole.DONOR,
    });

    expect(prisma.user.create).toHaveBeenCalledWith({
      data: {
        name: 'Pantry Donor',
        email: 'donor@example.invalid',
        role: UserRole.DONOR,
        location: null,
      },
      select: {
        id: true,
        name: true,
        role: true,
        location: true,
        createdAt: true,
      },
    });
    expect(result).toEqual(profile);
    expect(result).not.toHaveProperty('passwordHash');
  });

  it('rejects duplicate email addresses', async () => {
    prisma.user.findUnique.mockResolvedValue({ id: 'existing-profile' });

    await expect(
      service.create({
        name: 'Pantry Donor',
        email: 'donor@example.invalid',
        role: UserRole.DONOR,
      }),
    ).rejects.toThrow(ConflictException);
    expect(prisma.user.create).not.toHaveBeenCalled();
  });
});
