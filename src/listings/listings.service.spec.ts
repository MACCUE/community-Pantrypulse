import { BadRequestException, NotFoundException } from '@nestjs/common';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PrismaService } from '../prisma/prisma.service';
import { ListingsService } from './listings.service';

describe('ListingsService', () => {
  let service: ListingsService;
  let prisma: {
    user: { findUnique: ReturnType<typeof vi.fn> };
    surplusListing: { create: ReturnType<typeof vi.fn> };
  };

  beforeEach(() => {
    prisma = {
      user: { findUnique: vi.fn() },
      surplusListing: { create: vi.fn() },
    };
    service = new ListingsService(prisma as unknown as PrismaService);
  });

  it('creates a listing for an authorized donor', async () => {
    prisma.user.findUnique.mockResolvedValue({ id: 'donor-1', role: 'DONOR' });
    prisma.surplusListing.create.mockResolvedValue({ id: 'listing-1' });

    await service.create({
      donorId: 'donor-1',
      title: 'Fresh vegetables',
      description: 'Community surplus',
      category: 'Vegetables',
      totalQuantity: 10,
      unit: 'kg',
      expiresAt: '2030-01-02T12:00:00.000Z',
      pickupStart: '2030-01-01T10:00:00.000Z',
      pickupEnd: '2030-01-01T12:00:00.000Z',
    });

    expect(prisma.surplusListing.create).toHaveBeenCalledOnce();
  });

  it('rejects a recipient creating a listing', async () => {
    prisma.user.findUnique.mockResolvedValue({ id: 'recipient-1', role: 'RECIPIENT' });

    await expect(
      service.create({
        donorId: 'recipient-1',
        title: 'Fresh bread',
        category: 'Bakery',
        totalQuantity: 5,
        unit: 'items',
        expiresAt: '2030-01-02T12:00:00.000Z',
        pickupStart: '2030-01-01T10:00:00.000Z',
        pickupEnd: '2030-01-01T12:00:00.000Z',
      }),
    ).rejects.toThrow(BadRequestException);
  });

  it('throws when the donor does not exist', async () => {
    prisma.user.findUnique.mockResolvedValue(null);

    await expect(
      service.create({
        donorId: 'missing',
        title: 'Fresh bread',
        category: 'Bakery',
        totalQuantity: 5,
        unit: 'items',
        expiresAt: '2030-01-02T12:00:00.000Z',
        pickupStart: '2030-01-01T10:00:00.000Z',
        pickupEnd: '2030-01-01T12:00:00.000Z',
      }),
    ).rejects.toThrow(NotFoundException);
  });
});
