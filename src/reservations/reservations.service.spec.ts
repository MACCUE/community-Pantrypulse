import { BadRequestException, NotFoundException } from '@nestjs/common';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ReservationStatus } from '../generated/prisma/enums';
import { PrismaService } from '../prisma/prisma.service';
import { ReservationsService } from './reservations.service';

describe('ReservationsService', () => {
  let service: ReservationsService;
  let tx: {
    surplusListing: {
      findUnique: ReturnType<typeof vi.fn>;
      updateMany: ReturnType<typeof vi.fn>;
    };
    reservation: {
      create: ReturnType<typeof vi.fn>;
      findUnique: ReturnType<typeof vi.fn>;
      update: ReturnType<typeof vi.fn>;
    };
    impactLog: {
      create: ReturnType<typeof vi.fn>;
    };
  };
  let prisma: {
    user: { findUnique: ReturnType<typeof vi.fn> };
    $transaction: ReturnType<typeof vi.fn>;
  };

  beforeEach(() => {
    tx = {
      surplusListing: {
        findUnique: vi.fn(),
        updateMany: vi.fn(),
      },
      reservation: {
        create: vi.fn(),
        findUnique: vi.fn(),
        update: vi.fn(),
      },
      impactLog: {
        create: vi.fn(),
      },
    };

    prisma = {
      user: { findUnique: vi.fn() },
      $transaction: vi.fn((cb: (transactionClient: typeof tx) => unknown) => cb(tx)),
    };

    service = new ReservationsService(prisma as unknown as PrismaService);
  });

  it('reserves available stock with a conditional atomic decrement', async () => {
    prisma.user.findUnique.mockResolvedValue({ id: 'recipient-1', role: 'RECIPIENT' });
    tx.surplusListing.findUnique.mockResolvedValue({
      id: 'listing-1', status: 'AVAILABLE', remainingQuantity: 6, unit: 'kg',
      pickupEnd: new Date(Date.now() + 60_000), expiresAt: new Date(Date.now() + 120_000),
    });
    tx.surplusListing.updateMany.mockResolvedValueOnce({ count: 1 }).mockResolvedValueOnce({ count: 0 });
    tx.reservation.create.mockResolvedValue({ id: 'reservation-1', pickupCode: 'ABC123' });

    const result = await service.create({ listingId: 'listing-1', recipientId: 'recipient-1', quantity: 2 });

    expect(result).toMatchObject({ id: 'reservation-1', pickupCode: 'ABC123' });
    expect(tx.surplusListing.updateMany).toHaveBeenNthCalledWith(1, expect.objectContaining({
      where: expect.objectContaining({ remainingQuantity: { gte: 2 }, status: 'AVAILABLE' }),
      data: { remainingQuantity: { decrement: 2 } },
    }));
    expect(tx.reservation.create).toHaveBeenCalledOnce();
  });

  it('rejects a claim when the conditional stock decrement loses a race', async () => {
    prisma.user.findUnique.mockResolvedValue({ id: 'recipient-1', role: 'RECIPIENT' });
    tx.surplusListing.findUnique
      .mockResolvedValueOnce({
        id: 'listing-1', status: 'AVAILABLE', remainingQuantity: 2, unit: 'kg',
        pickupEnd: new Date(Date.now() + 60_000), expiresAt: new Date(Date.now() + 120_000),
      })
      .mockResolvedValueOnce({
        id: 'listing-1', status: 'AVAILABLE', remainingQuantity: 0, unit: 'kg',
        pickupEnd: new Date(Date.now() + 60_000), expiresAt: new Date(Date.now() + 120_000),
      });
    tx.surplusListing.updateMany.mockResolvedValue({ count: 0 });

    await expect(service.create({ listingId: 'listing-1', recipientId: 'recipient-1', quantity: 2 }))
      .rejects.toThrow('Only 0 kg remaining');
    expect(tx.reservation.create).not.toHaveBeenCalled();
  });

  it('completes a valid reservation and creates an impact log', async () => {
    tx.reservation.findUnique.mockResolvedValue({
      id: 'res-1',
      listingId: 'listing-1',
      pickupCode: 'ABC123',
      quantityClaimed: 4,
      status: ReservationStatus.RESERVED,
      listing: { id: 'listing-1' },
    });

    const completedReservation = {
      id: 'res-1',
      listingId: 'listing-1',
      pickupCode: 'ABC123',
      quantityClaimed: 4,
      status: ReservationStatus.PICKED_UP,
    };
    tx.reservation.update.mockResolvedValue(completedReservation);
    tx.impactLog.create.mockResolvedValue({ id: 'log-1' });

    const result = await service.complete('res-1', 'ABC123');

    expect(result).toEqual(completedReservation);
    expect(tx.impactLog.create).toHaveBeenCalledWith({
      data: {
        listingId: 'listing-1',
        reservationId: 'res-1',
        estimatedMealsEquiv: 8,
        estimatedKgSaved: 2,
      },
    });
  });

  it('throws NotFoundException if reservation does not exist', async () => {
    tx.reservation.findUnique.mockResolvedValue(null);

    await expect(service.complete('missing', 'ABC123')).rejects.toThrow(NotFoundException);
  });

  it('rejects a donor trying to reserve a listing', async () => {
    prisma.user.findUnique.mockResolvedValue({ id: 'donor-1', role: 'DONOR' });

    await expect(
      service.create({ listingId: 'listing-1', recipientId: 'donor-1', quantity: 1 }),
    ).rejects.toThrow('Only recipient users can reserve listings');
    expect(prisma.$transaction).not.toHaveBeenCalled();
  });

  it('throws BadRequestException if pickup code is invalid', async () => {
    tx.reservation.findUnique.mockResolvedValue({
      id: 'res-1',
      pickupCode: 'ABC123',
      status: ReservationStatus.RESERVED,
    });

    await expect(service.complete('res-1', 'WRONG')).rejects.toThrow(BadRequestException);
  });

  it('throws BadRequestException if reservation is already PICKED_UP', async () => {
    tx.reservation.findUnique.mockResolvedValue({
      id: 'res-1',
      pickupCode: 'ABC123',
      status: ReservationStatus.PICKED_UP,
    });

    await expect(service.complete('res-1', 'ABC123')).rejects.toThrow(BadRequestException);
  });
});
