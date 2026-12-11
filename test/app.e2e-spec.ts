import { Test, TestingModule } from '@nestjs/testing';
import { INestApplication, ValidationPipe } from '@nestjs/common';
import request from 'supertest';
import { App } from 'supertest/types';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppModule } from './../src/app.module';
import { PrismaService } from './../src/prisma/prisma.service';

describe('AppController (e2e)', () => {
  let app: INestApplication<App>;
  let prisma: {
    user: {
      findUnique: ReturnType<typeof vi.fn>;
      create: ReturnType<typeof vi.fn>;
    };
    surplusListing: {
      create: ReturnType<typeof vi.fn>;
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
      aggregate: ReturnType<typeof vi.fn>;
    };
    $transaction: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    prisma = {
      user: { findUnique: vi.fn(), create: vi.fn() },
      surplusListing: {
        create: vi.fn(),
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
        aggregate: vi.fn(),
      },
      $transaction: vi.fn(),
    };
    prisma.$transaction.mockImplementation(
      (operation: (transactionClient: typeof prisma) => Promise<unknown>) =>
        operation(prisma),
    );

    const moduleFixture: TestingModule = await Test.createTestingModule({
      imports: [AppModule],
    })
      .overrideProvider(PrismaService)
      .useValue(prisma)
      .compile();

    app = moduleFixture.createNestApplication();
    app.useGlobalPipes(new ValidationPipe({ whitelist: true, transform: true }));
    await app.init();
  });

  it('/ (GET)', () => {
    return request(app.getHttpServer())
      .get('/')
      .expect(200)
      .expect('PantryPulse API is running');
  });

  it('/health (GET)', () => {
    return request(app.getHttpServer())
      .get('/health')
      .expect(200)
      .expect({ status: 'ok', service: 'pantrypulse-api' });
  });

  it('creates a donor profile without returning password data', async () => {
    prisma.user.findUnique.mockResolvedValue(null);
    prisma.user.create.mockResolvedValue({
      id: 'donor-1',
      name: 'Pantry Donor',
      role: 'DONOR',
      location: null,
      createdAt: new Date('2026-12-04T00:00:00.000Z'),
    });

    const response = await request(app.getHttpServer())
      .post('/users')
      .send({ name: 'Pantry Donor', email: 'donor@example.invalid', role: 'DONOR' })
      .expect(201);

    expect(response.body).toMatchObject({ id: 'donor-1', role: 'DONOR' });
    expect(response.body).not.toHaveProperty('passwordHash');
  });

  it('does not allow public profile registration with the ADMIN role', () => {
    return request(app.getHttpServer())
      .post('/users')
      .send({ name: 'Public Admin', email: 'admin@example.invalid', role: 'ADMIN' })
      .expect(400);
  });

  it('rejects a reservation with a non-positive quantity', () => {
    return request(app.getHttpServer())
      .post('/reservations')
      .send({ listingId: 'listing-1', recipientId: 'recipient-1', quantity: 0 })
      .expect(400);
  });

  it('rejects malformed pickup codes before reaching the service', () => {
    return request(app.getHttpServer())
      .patch('/reservations/reservation-1/complete')
      .send({ pickupCode: 'bad' })
      .expect(400);
  });

  it('uses registered donor and recipient IDs through listing, reservation, and pickup', async () => {
    const now = Date.now();
    const donorProfile = {
      id: 'generated-donor-profile',
      name: 'Pantry Donor',
      role: 'DONOR',
      location: null,
      createdAt: new Date('2026-12-04T00:00:00.000Z'),
    };
    const recipientProfile = {
      id: 'generated-recipient-profile',
      name: 'Community Recipient',
      role: 'RECIPIENT',
      location: null,
      createdAt: new Date('2026-12-04T00:00:00.000Z'),
    };
    const listing = {
      id: 'listing-1',
      donorId: donorProfile.id,
      title: 'Seasonal vegetables',
      description: 'Fresh vegetables',
      category: 'produce',
      totalQuantity: 5,
      remainingQuantity: 5,
      unit: 'kg',
      expiresAt: new Date(now + 3 * 60 * 60 * 1000),
      pickupStart: new Date(now + 60 * 60 * 1000),
      pickupEnd: new Date(now + 2 * 60 * 60 * 1000),
      status: 'AVAILABLE',
    };
    const reservation = {
      id: 'reservation-1',
      listingId: listing.id,
      recipientId: recipientProfile.id,
      quantityClaimed: 2,
      pickupCode: 'ABC123',
      status: 'RESERVED',
    };

    prisma.user.findUnique
      .mockResolvedValueOnce(null)
      .mockResolvedValueOnce(null)
      .mockResolvedValueOnce(donorProfile)
      .mockResolvedValueOnce(recipientProfile);
    prisma.user.create
      .mockResolvedValueOnce(donorProfile)
      .mockResolvedValueOnce(recipientProfile);
    prisma.surplusListing.create.mockResolvedValue(listing);
    prisma.surplusListing.findUnique.mockResolvedValue(listing);
    prisma.surplusListing.updateMany
      .mockResolvedValueOnce({ count: 1 })
      .mockResolvedValueOnce({ count: 0 });
    prisma.reservation.create.mockResolvedValue(reservation);
    prisma.reservation.findUnique.mockResolvedValue({
      ...reservation,
      listing,
    });
    prisma.reservation.update.mockResolvedValue({
      ...reservation,
      status: 'PICKED_UP',
      completedAt: new Date(),
    });
    prisma.impactLog.create.mockResolvedValue({
      id: 'impact-1',
      listingId: listing.id,
      reservationId: reservation.id,
      estimatedKgSaved: 1,
      estimatedMealsEquiv: 4,
    });
    prisma.impactLog.aggregate.mockResolvedValue({
      _count: { _all: 1 },
      _sum: { estimatedKgSaved: 1, estimatedMealsEquiv: 4 },
    });

    const donorRegistration = await request(app.getHttpServer())
      .post('/users')
      .send({ name: donorProfile.name, email: 'donor@example.invalid', role: donorProfile.role })
      .expect(201);
    const recipientRegistration = await request(app.getHttpServer())
      .post('/users')
      .send({
        name: recipientProfile.name,
        email: 'recipient@example.invalid',
        role: recipientProfile.role,
      })
      .expect(201);

    expect(donorRegistration.body.id).toBe(donorProfile.id);
    expect(recipientRegistration.body.id).toBe(recipientProfile.id);

    const createdListing = await request(app.getHttpServer())
      .post('/listings')
      .send({
        donorId: donorRegistration.body.id,
        title: listing.title,
        description: listing.description,
        category: listing.category,
        totalQuantity: listing.totalQuantity,
        unit: listing.unit,
        expiresAt: listing.expiresAt.toISOString(),
        pickupStart: listing.pickupStart.toISOString(),
        pickupEnd: listing.pickupEnd.toISOString(),
      })
      .expect(201);
    expect(createdListing.body.id).toBe(listing.id);

    await request(app.getHttpServer())
      .post('/reservations')
      .send({ listingId: listing.id, recipientId: recipientRegistration.body.id, quantity: 2 })
      .expect(201)
      .expect(({ body }) => {
        expect(body).toMatchObject({ id: reservation.id, pickupCode: 'ABC123' });
      });

    await request(app.getHttpServer())
      .patch(`/reservations/${reservation.id}/complete`)
      .send({ pickupCode: reservation.pickupCode })
      .expect(200)
      .expect(({ body }) => expect(body.status).toBe('PICKED_UP'));

    await request(app.getHttpServer())
      .get('/impact-logs/summary')
      .expect(200)
      .expect({
        completedPickups: 1,
        estimatedKgSaved: 1,
        estimatedMealsEquiv: 4,
      });
    expect(prisma.impactLog.create).toHaveBeenCalledWith({
      data: {
        listingId: listing.id,
        reservationId: reservation.id,
        estimatedMealsEquiv: 4,
        estimatedKgSaved: 1,
      },
    });
  });

  it('rejects a reservation when available stock is insufficient', () => {
    const listing = {
      id: 'listing-1',
      status: 'AVAILABLE',
      remainingQuantity: 1,
      unit: 'kg',
      pickupEnd: new Date(Date.now() + 60_000),
      expiresAt: new Date(Date.now() + 120_000),
    };
    prisma.user.findUnique.mockResolvedValue({ id: 'recipient-1', role: 'RECIPIENT' });
    prisma.surplusListing.findUnique.mockResolvedValue(listing);
    prisma.surplusListing.updateMany.mockResolvedValue({ count: 0 });

    return request(app.getHttpServer())
      .post('/reservations')
      .send({ listingId: 'listing-1', recipientId: 'recipient-1', quantity: 2 })
      .expect(400)
      .expect(({ body }) => {
        expect(body.message).toContain('Only 1 kg remaining');
      });
  });

  it('rejects a validly formatted but incorrect pickup code', () => {
    prisma.reservation.findUnique.mockResolvedValue({
      id: 'reservation-1',
      pickupCode: 'ABC123',
      status: 'RESERVED',
    });

    return request(app.getHttpServer())
      .patch('/reservations/reservation-1/complete')
      .send({ pickupCode: 'FFFFFF' })
      .expect(400);
  });

  afterEach(async () => {
    await app.close();
  });
});
