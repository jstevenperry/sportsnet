/*
 * Copyright 2015-2021, James Steven Perry. All rights reserved.
 */

package com.jstevenperry.sportsnet.nba.service;

import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.persistence.TournamentParticipantDao;
import com.jstevenperry.sportsnet.framework.service.AbstractTournamentRunnerService;
import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import com.jstevenperry.sportsnet.nba.config.NbaNetworkProperties;
import com.jstevenperry.sportsnet.nba.config.NbaNetworkUtils;
import com.jstevenperry.sportsnet.nba.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;
import com.jstevenperry.sportsnet.nba.service.plugins.NbaPlayoffPlugin2008;
import com.jstevenperry.sportsnet.nba.service.plugins.NbaPlayoffPlugin2022;
import com.jstevenperry.sportsnet.nba.service.plugins.NbaPlayoffPlugin2023;
import org.springframework.beans.factory.InitializingBean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.UUID;

@Service
public class NbaTournamentRunnerService extends AbstractTournamentRunnerService<NbaSeasonData> implements InitializingBean {

    private final SportsnetProperties sportsnetProperties;
    private final NbaNetworkProperties networkProperties;

    private final UUID serviceId;

    public NbaTournamentRunnerService(@Qualifier("nbaSeasonDataDao") final SeasonDataDao<NbaSeasonData> seasonDataDao,
                                      @Qualifier("nbaTournamentParticipantDao") final TournamentParticipantDao tournamentParticipantDao,
                                      @Qualifier("nbaNetworkUtils") final AbstractNetworkUtils networkUtils,
                                      final SportsnetProperties sportsnetProperties,
                                      final NbaNetworkProperties networkProperties) {
        super(seasonDataDao, tournamentParticipantDao, networkUtils, sportsnetProperties, networkProperties);
        this.sportsnetProperties = sportsnetProperties;
        this.networkProperties = networkProperties;
        this.serviceId = UUID.randomUUID();
    }

    @Override
    public String getNetworkType() {
        return NbaNetworkUtils.NETWORK_TYPE;
    }

    @Override
    protected String getSportsSpecificUri() {
        return sportsnetProperties.getSportsnetNbaUri();
    }

    @Override
    protected UUID getServiceId() {
        return this.serviceId;
    }

    @Override
    protected String getSport() {
        return networkProperties.getSport();
    }

    @Override
    public List<Double> seasonDataAsDoubleList(final NbaSeasonData seasonData, final Double resultClass, final boolean isTraining) {
        return NbaSeasonData.seasonDataAsDoubleList(seasonData, resultClass, isTraining);
    }

    @Override
    public void afterPropertiesSet() {
        loadPlugins();
    }

    private void loadPlugins() {
        //
        // Add plugins here
        super.getPluginMap().put(2008, new NbaPlayoffPlugin2008(getSeasonDataDao()));
        super.getPluginMap().put(2022, new NbaPlayoffPlugin2022(getSeasonDataDao()));
        super.getPluginMap().put(2023, new NbaPlayoffPlugin2023(getSeasonDataDao()));
    }
}
